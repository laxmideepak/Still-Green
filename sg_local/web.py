"""Local control surface for the presence daemon.

The server binds to loopback by default and serves two things: a small control
page (``sg_local/static``) and a JSON API used by that page, the hosted
dashboard and the capture extension.

Security model:

* Only Slack is contacted for token verification; the control surface never
  sends credentials to the hosted dashboard.
* The access code is stored in ``bridge.json`` with mode 0600, or supplied with
  ``SG_LOCAL_BRIDGE_CODE``. It is required by state and mutation endpoints.
* Token values are never returned by the API, written to logs, or included in
  error messages.
* The ``Host`` header must name this machine, so a DNS-rebinding page cannot
  talk to the server as if it were its own site.
* CORS headers are sent only on ``/api`` responses and only to an allowlist of
  origins. The control page, which contains the access code, is never readable
  from another origin.
"""

from __future__ import annotations

import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import socket
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from functools import lru_cache
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse, urlsplit

from . import __version__, activity, config, diagnostics, errors, launchd, schedule, state
from .slack import SlackAPIError, SlackClient, redact

BRIDGE_PATH = config.CONFIG_DIR / "bridge.json"
DEFAULT_PORT = 8765
MAX_BODY = 64 * 1024
REQUEST_TIMEOUT = 15
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
DASHBOARD_ORIGINS = ("https://stillgreen.vercel.app",)
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
WILDCARD_HOSTS = frozenset({"0.0.0.0", "::"})
LOG_RE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2}) (\w+) (?:\[([^\]]*)\] )?(.*)$"
)
# Dashes that sneak in when a code is copied from chat or a document.
_DASHES = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-"})


# --------------------------------------------------------------------- bridge


def generate_code() -> str:
    groups = ["".join(secrets.choice(CODE_ALPHABET) for _ in range(4)) for _ in range(3)]
    return "SG-" + "-".join(groups)


def normalize_code(value: str) -> str:
    """Canonical form for comparing codes: dashes unified, no spaces, upper case.

    The dashboard and extension apply the same rules before sending a code.
    """
    return re.sub(r"\s+", "", value.translate(_DASHES)).upper()


def env_code() -> str:
    return (os.environ.get("SG_LOCAL_BRIDGE_CODE") or "").strip()


def _write_code(code: str) -> str:
    config.ensure_dirs()
    config.atomic_write(
        BRIDGE_PATH,
        json.dumps({"code": code, "created_at": config.now_iso()}, indent=2) + "\n",
    )
    return code


def load_code(create: bool = True) -> str:
    if env_code():
        return env_code()
    if BRIDGE_PATH.exists():
        try:
            payload = json.loads(BRIDGE_PATH.read_text(encoding="utf-8"))
            code = str(payload.get("code") or "")
            if code:
                return code
        except (OSError, json.JSONDecodeError):
            pass
    return _write_code(generate_code()) if create else ""


def open_key() -> str:
    """A key only this user can read (0600 file), put in the URL that
    ``sg-local web --open`` opens. The page embeds the access code only when
    the key matches, so another account on the same computer cannot read the
    code with a plain request to 127.0.0.1."""
    path = config.CONFIG_DIR / "open-key"
    try:
        key = path.read_text(encoding="utf-8").strip()
        if key:
            return key
    except OSError:
        pass
    config.ensure_dirs()
    key = secrets.token_urlsafe(24)
    config.atomic_write(path, key + "\n")
    return key


def rotate_code() -> str:
    if env_code():
        raise config.ConfigError(
            "SG_LOCAL_BRIDGE_CODE is set; change it in the environment instead"
        )
    return _write_code(generate_code())


def port_from_env() -> int:
    raw = os.environ.get("SG_LOCAL_WEB_PORT") or str(DEFAULT_PORT)
    try:
        port = int(raw)
    except ValueError:
        raise config.ConfigError("SG_LOCAL_WEB_PORT must be a port number") from None
    if not 0 <= port <= 65535:
        raise config.ConfigError("SG_LOCAL_WEB_PORT must be between 0 and 65535")
    return port


def _env_list(name: str) -> list[str]:
    raw = os.environ.get(name, "")
    return [item.strip().rstrip("/").lower() for item in raw.split(",") if item.strip()]


def origin_allowed(origin: str | None) -> bool:
    if not origin:
        return True  # same-origin fetch or a non-browser client
    origin = origin.rstrip("/").lower()
    if origin in DASHBOARD_ORIGINS or origin in _env_list("SG_LOCAL_WEB_ORIGIN"):
        return True
    parsed = urlparse(origin)
    if parsed.scheme in {"http", "https"} and (parsed.hostname or "") in LOOPBACK_HOSTS:
        return True
    if (
        os.environ.get("SG_LOCAL_ALLOW_EXTENSIONS", "1") == "1"
        and parsed.scheme in {"chrome-extension", "moz-extension"}
    ):
        # Unpacked extensions get a random ID, so the scheme is the allowlist
        # entry. The access code remains the actual credential.
        return True
    return False


def host_allowed(host_header: str | None, bound_host: str) -> bool:
    """Is ``Host`` a name for this server (and not a rebound attacker domain)?"""
    try:
        name = (urlsplit(f"//{host_header or ''}").hostname or "").lower()
    except ValueError:
        return False
    if not name:
        return False
    if name in LOOPBACK_HOSTS:
        return True
    extra = _env_list("SG_LOCAL_WEB_HOSTS")
    if name in extra:
        return True
    # A server bound to the network is reached by its LAN or public name;
    # without an explicit list, accept any name there.
    return bound_host not in LOOPBACK_HOSTS and not extra


class FailureThrottle:
    """Refuse a client for a while after too many wrong access codes.

    Matters once the server is reachable from the internet (``sg-local
    cloud``). Clients are told apart by ``client_key``, which sees through a
    trusted proxy, so one visitor's wrong codes never lock out another.
    """

    def __init__(self, limit: int = 10, window: float = 60.0, max_keys: int = 10_000) -> None:
        self.limit = limit
        self.window = window
        self.max_keys = max_keys
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> int:
        times = self._failures.get(key)
        if not times:
            return 0
        while times and now - times[0] > self.window:
            times.popleft()
        if not times:
            del self._failures[key]
        return len(times)

    def blocked(self, key: str) -> bool:
        with self._lock:
            return self._recent(key, time.monotonic()) >= self.limit

    def fail(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            if key not in self._failures and len(self._failures) >= self.max_keys:
                # Forget clients whose failures have all expired, then, if
                # still full, the ones that failed longest ago.
                self._failures = {
                    k: v for k, v in self._failures.items() if v and now - v[-1] <= self.window
                }
                while len(self._failures) >= self.max_keys:
                    del self._failures[next(iter(self._failures))]
            self._failures.setdefault(key, deque()).append(now)


def client_key(peer: str, headers: Any) -> str:
    """The address to rate-limit: the real visitor when behind a trusted proxy.

    Forwarding headers are only believed when SG_LOCAL_TRUSTED_PROXY names
    the proxy in front ("caddy" in docker-compose.yml, "fly" in fly.toml), and
    only the header that proxy itself sets; otherwise anyone could pick their
    own key.
    """
    address = peer
    proxy = os.environ.get("SG_LOCAL_TRUSTED_PROXY", "").lower()
    if proxy == "fly":
        address = (headers.get("Fly-Client-IP") or "").strip() or peer
    elif proxy == "caddy":
        # Caddy adds the address it saw as the last X-Forwarded-For entry.
        address = (headers.get("X-Forwarded-For") or "").split(",")[-1].strip() or peer
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return address
    if parsed.version == 6:
        # One IPv6 user usually owns a whole /64.
        return str(ipaddress.ip_network(f"{parsed}/64", strict=False))
    return str(parsed)


THROTTLE = FailureThrottle()


# --------------------------------------------------------------------- helpers


def _safe_workspace(
    workspace: dict[str, Any], live: dict[str, Any] | None, daemon_running: bool
) -> dict[str, Any]:
    live = live or {}
    paused = bool(workspace.get("paused"))
    last_error_code = None
    if live:
        status = str(live.get("status") or "starting")
        connected = bool(live.get("connected"))
        reason = str(live.get("reason") or "")
        last_error = live.get("last_error")
        last_error_code = live.get("last_error_code")
        stats = live.get("stats") or {}
    elif not daemon_running:
        status = "paused" if paused else "daemon_stopped"
        connected = False
        reason = "Stillgreen isn't running"
        last_error = None
        stats = {}
    else:
        status = "starting"
        connected = False
        reason = "connecting to Slack"
        last_error = None
        stats = {}
    # Three separate questions: is Slack accepting the login (auth), what
    # does Slack show right now (presence), and when did Slack last confirm
    # "active" (presence_verified_at). Only a running daemon knows the first
    # two; a rejected login stays rejected until it is captured again.
    auth = live.get("auth") if live.get("auth") in {"ok", "rejected"} else "unknown"
    if status == "invalid_token":
        auth = "rejected"
    presence = live.get("presence") if live.get("presence") in PRESENCE_VALUES else "unknown"
    if not daemon_running:
        auth = "rejected" if auth == "rejected" else "unknown"
        presence = "unknown"
    if not connected:
        presence = "unknown"
    info = None
    if last_error:
        if last_error_code not in errors.CATALOGUE:
            last_error_code = "workspace_invalid" if status == "invalid_config" else errors.classify_text(str(last_error))
        info = errors.entry(str(last_error_code))
    return {
        "team_id": str(workspace.get("team_id") or ""),
        "name": str(workspace.get("name") or workspace.get("team_id") or "Workspace"),
        "user_id": str(workspace.get("user_id") or ""),
        "paused": paused,
        "status": status,
        "connected": connected,
        "reason": reason,
        "last_presence": live.get("last_presence"),
        "last_error": redact(str(last_error)) if last_error else None,
        "last_error_info": info,
        "auth": auth,
        "presence": presence,
        "presence_verified_at": live.get("presence_verified_at") or None,
        "stats": stats if isinstance(stats, dict) else {},
        "added_at": workspace.get("added_at"),
    }


PRESENCE_VALUES = frozenset({"active", "away", "manual_away", "unknown"})


def _moment(value: Any) -> datetime | None:
    try:
        parsed = config.parse_iso(str(value))
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def build_health(pid: int | None, runtime: dict[str, Any] | None) -> dict[str, Any]:
    """Is the daemon running, and could Slack be reached on the last try?

    Uses the daemon's own traffic to Slack and the last diagnostics run,
    whichever is newer. Never contacts Slack itself.
    """
    candidates = []
    slack = (runtime or {}).get("slack")
    if isinstance(slack, dict) and isinstance(slack.get("reachable"), bool):
        candidates.append(slack)
    cached = diagnostics.load_network_result()
    if cached:
        candidates.append(cached)
    dated = [(item, _moment(item.get("checked_at"))) for item in candidates]
    dated = [(item, moment) for item, moment in dated if moment is not None]
    latest = max(dated, key=lambda pair: pair[1])[0] if dated else None
    return {
        "daemon": bool(pid),
        "slack_reachable": latest["reachable"] if latest else None,
        "checked_at": latest.get("checked_at") if latest else None,
        "slack_error_code": (latest.get("code") or None) if latest and not latest["reachable"] else None,
    }


def autostart_status() -> dict[str, Any]:
    """Does Stillgreen start by itself when the person logs in?

    Only macOS has a login item today (``./sg-local install-launchd``). On a
    server the container's restart policy starts it again instead.
    """
    if sys.platform == "darwin":
        enabled = launchd.installed()
        return {
            "supported": True,
            "enabled": enabled,
            "command": "./sg-local uninstall-launchd" if enabled else "./sg-local install-launchd",
            "note": (
                "Stillgreen starts by itself when you log in to this Mac."
                if enabled
                else "Stillgreen does not start by itself when you log in. To turn that on, run this on the Mac:"
            ),
        }
    return {
        "supported": False,
        "enabled": None,
        "command": None,
        "note": (
            "Only built in on macOS. On a server, Docker starts Stillgreen again by itself. "
            "Elsewhere, run ./sg-local start after you log in."
        ),
    }


def _tone(level: str, message: str) -> str:
    lowered = message.lower()
    if "presence is active" in lowered or "connected to slack websocket" in lowered:
        return "green"
    if (
        "presence is away" in lowered
        or "reconnect" in lowered
        or "rejected" in lowered
        or "error" in lowered
        or level in {"WARNING", "ERROR", "CRITICAL"}
    ):
        return "amber"
    return "muted"


def _plural(count: str, one: str, many: str) -> str:
    return f"{count} {one if count == '1' else many}"


# The daemon's log lines in plain words, for the activity feeds on the control
# page and the web dashboard. Times, pids and ISO stamps are left out: each
# entry carries its own "at" timestamp, which the browser formats. Lines that
# match nothing are shown as written.
_SUMMARIES: list[tuple[re.Pattern[str], Any]] = [
    (re.compile(r"^connected to slack websocket", re.I), "Connected to Slack"),
    (re.compile(r"^received hello from slack", re.I), "Slack confirmed the connection"),
    (re.compile(r"^presence is active", re.I), "Slack shows you as active"),
    (re.compile(r"^presence still active", re.I), "Slack still shows you as active"),
    (re.compile(r"^presence is manually away", re.I), "You set yourself away, so it was left alone"),
    (re.compile(r"^presence is (\S+); reconnecting", re.I), "Slack showed you as away, so Stillgreen reconnected"),
    (re.compile(r"^reconnecting to reset presence", re.I), "Reconnecting so Slack can show you as active"),
    (re.compile(r"^slack asked the client to reconnect", re.I), "Slack asked for a fresh connection"),
    (re.compile(r"^websocket closed", re.I), "The connection to Slack closed. Reconnecting"),
    (re.compile(r"^websocket connection failed", re.I), "Couldn't connect to Slack. Trying again"),
    (re.compile(r"^connection failed; retrying in (\d+)s", re.I), lambda wait: f"Couldn't connect to Slack. Trying again in {wait} s"),
    (re.compile(r"^connection lasted \S+; retrying in (\d+)s", re.I), lambda wait: f"Connection dropped. Trying again in {wait} s"),
    (re.compile(r"^starting presence session", re.I), "Opened the Slack connection"),
    (re.compile(r"^presence session stopped \((.+)\)", re.I),
     lambda why: "Closed the Slack connection" if why.lower() == "stopped" else f"Closed the Slack connection ({why.replace('_', ' ')})"),
    (re.compile(r"^starting session for (.+)", re.I), lambda name: f"Starting {name}"),
    (re.compile(r"^stopping session for (.+?) \((.+)\)", re.I), lambda name, why: f"Stopped {name} ({why})"),
    (re.compile(r"^stopping \d+ session", re.I), "Stopping all workspaces"),
    (re.compile(r"^session for (.+?) stopped; retrying in (\d+)s", re.I), lambda name, wait: f"{name} stopped. Trying again in {wait} s"),
    (re.compile(r"^mode: inside schedule", re.I), "Inside your schedule"),
    (re.compile(r"^mode: outside schedule", re.I), "Outside your schedule"),
    (re.compile(r"^mode: paused until resumed", re.I), "Paused until you resume"),
    (re.compile(r"^mode: paused", re.I), "Paused for a while"),
    (re.compile(r"^mode: stay online", re.I), "Keep me online started"),
    (re.compile(r"^mode: always on", re.I), "Always on"),
    (re.compile(r"^mode: only when you ask", re.I), "Off until you use Keep me online"),
    (re.compile(r"^config (?:re)?loaded: (\d+) workspace", re.I),
     lambda count: f"Settings loaded: {_plural(count, 'workspace', 'workspaces')}"),
    (re.compile(r"^cannot reload config", re.I), "Couldn't read the settings file"),
    (re.compile(r"^daemon started", re.I), "Stillgreen started"),
    (re.compile(r"^daemon (?:stopping|shutting down)", re.I), "Stillgreen is stopping"),
    (re.compile(r"^control page listening", re.I), "Control page started"),
    (re.compile(r"^control page not started", re.I), "The control page couldn't start yet. Trying again"),
    (re.compile(r"^tokens for (.+?) were rejected", re.I),
     lambda name: f"Slack signed {name} out. Capture it again with the extension"),
    (re.compile(r"^workspace (.+) was removed from config", re.I), lambda name: f"Removed {name}"),
    (re.compile(r"^presence check failed", re.I), "Couldn't check your status. Trying again"),
    (re.compile(r"^ping failed", re.I), "A check-in with Slack failed. Reconnecting"),
]


def summarize(message: str) -> str:
    """One activity line in plain words."""
    text = message.strip()
    for pattern, phrase in _SUMMARIES:
        match = pattern.match(text)
        if match:
            return phrase if isinstance(phrase, str) else phrase(*match.groups())
    return text[:1].upper() + text[1:]


def _server_timezone() -> str:
    """The name of this machine's time zone, e.g. "UTC" or "Europe/Berlin"."""
    name = os.environ.get("TZ", "").strip().lstrip(":")
    if name and ("/" in name or name.upper() == "UTC") and not name.startswith("/"):
        return name
    try:
        target = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in target:
            zone = target.split("zoneinfo/", 1)[1]
            return "UTC" if zone in {"Etc/UTC", "Etc/UCT", "Etc/Universal", "Etc/Zulu", "UCT", "Universal", "Zulu"} else zone
    except OSError:
        pass
    return datetime.now().astimezone().tzname() or ""


def _log_timestamp(date: str, clock: str) -> str | None:
    # Log lines use the daemon's local time. Send it with its UTC offset so a
    # browser in another time zone can show the right local time.
    try:
        moment = datetime.strptime(f"{date} {clock}", "%Y-%m-%d %H:%M:%S").astimezone()
    except ValueError:
        return None
    return moment.isoformat(timespec="seconds")


# How many log lines to read for the activity card. The daemon writes a line
# when something changes, plus a "still active" line every 15 minutes per
# workspace, so this usually covers more than a day.
ACTIVITY_LOG_LINES = 1200


def _log_entries(lines: int = ACTIVITY_LOG_LINES) -> list[dict[str, Any]]:
    """The activity lines, oldest first, each with its time as ``dt``."""
    events: list[dict[str, Any]] = []
    for line in state.tail_log(lines).splitlines():
        match = LOG_RE.match(line)
        if not match:
            continue
        date, clock, level, workspace, message = match.groups()
        if level == "DEBUG" or workspace == WEB_LOG_NAME:
            continue
        text = redact(message)
        entry = {
            "date": date,
            "time": clock[:5],
            "at": _log_timestamp(date, clock),
            "workspace": workspace or "",
            "text": text,
            "summary": redact(summarize(message)),
            "tone": _tone(level, message),
            "level": level,
        }
        events.append(activity.dated(entry, date, clock) or {**entry, "dt": None})
    return events


def _activity(limit: int = 30, entries: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    if entries is None:
        entries = _log_entries(500)
    listed = [entry for entry in entries if not activity.is_heartbeat(entry)]
    return [{key: value for key, value in entry.items() if key != "dt"} for entry in reversed(listed[-limit:])]


def _activity_view(workspace_names: list[str]) -> dict[str, Any]:
    """The flat list (for older pages), the grouped feed and today's timeline."""
    entries = _log_entries()
    timed = [entry for entry in entries if entry["dt"] is not None]
    # Never let the summary break the whole page: older pages still get the list.
    try:
        feed: list[dict[str, Any]] | None = activity.build_feed(timed)
    except Exception:
        feed = None
    try:
        today = activity.build_today(timed, workspace_names, datetime.now().astimezone())
    except Exception:
        today = None
    return {"activity": _activity(entries=entries), "activity_feed": feed, "activity_today": today}


def build_state() -> dict[str, Any]:
    config_error = None
    try:
        cfg = config.load_config()
    except config.ConfigError as exc:
        cfg = config.default_config()
        config_error = str(exc)
    pid, runtime = state.live_runtime()
    runtime_workspaces = {
        str(item.get("team_id")): item
        for item in (runtime or {}).get("workspaces", [])
        if isinstance(item, dict)
    }
    workspaces = [
        _safe_workspace(workspace, runtime_workspaces.get(str(workspace.get("team_id"))), bool(pid))
        for workspace in cfg.get("workspaces", [])
        if isinstance(workspace, dict)
    ]
    current_schedule = cfg.get("schedule", {})
    try:
        active = schedule.is_within_schedule(current_schedule)
        boundary = schedule.next_boundary(current_schedule)
        summary = schedule.schedule_summary(current_schedule)
    except Exception:
        active, boundary, summary = True, None, "invalid schedule"
    active_workspaces = sum(1 for item in workspaces if item["connected"] and item["status"] == "active")
    # The pause/stay files are the source of truth: they change the moment a
    # request writes them, while the daemon's state file lags a few seconds.
    pause = config.read_pause()
    stay = config.read_stay()
    return {
        "ok": True,
        "app": "stillgreen",
        "version": __version__,
        "server_time": config.now_iso(),
        "server_timezone": _server_timezone(),
        "config_error": config_error,
        "daemon": {
            "running": bool(pid),
            "pid": pid,
            "started_at": (runtime or {}).get("started_at"),
            "updated_at": (runtime or {}).get("updated_at"),
            "stopped_at": (runtime or {}).get("stopped_at"),
            # The daemon runs older program files than the ones on disk.
            "update_pending": bool(pid) and state.update_pending(runtime),
        },
        "schedule": {
            **{key: current_schedule.get(key) for key in ("mode", "active_days", "start_time", "end_time", "timezone")},
            # The person picked or confirmed their hours at least once (a
            # scheduled config from before this field counts as chosen).
            "saved": bool(current_schedule.get("saved_at")) or current_schedule.get("mode") == "scheduled",
            "summary": summary,
            "active": active,
            "next_change": boundary.isoformat(timespec="seconds") if boundary else None,
        },
        "paused": pause is not None,
        "pause_until": (pause or {}).get("until"),
        "stay_active": stay is not None,
        "stay_until": (stay or {}).get("until"),
        "health": build_health(pid, runtime),
        "autostart": autostart_status(),
        "workspaces": workspaces,
        "connected_count": active_workspaces,
        **_activity_view([str(item.get("name") or "") for item in workspaces]),
    }


# ------------------------------------------------------------------ mutations
#
# Every change goes through config.update_config, which holds a file lock and
# refuses to touch a config file it cannot read.


def update_schedule(payload: dict[str, Any]) -> dict[str, Any]:
    mode = str(payload.get("mode") or "").strip()
    if mode not in schedule.MODES:
        raise config.ConfigError("mode must be 'always', 'manual' or 'scheduled'")

    def change(cfg: dict[str, Any]) -> None:
        current = cfg.get("schedule", {})
        if mode in {"always", "manual"}:
            updated = {
                "mode": mode,
                "active_days": current.get("active_days") or list(config.DAY_NAMES[:5]),
                "start_time": current.get("start_time") or "09:00",
                "end_time": current.get("end_time") or "17:00",
                "timezone": payload.get("timezone") or current.get("timezone") or "local",
            }
            schedule.resolve_timezone(updated["timezone"])
            updated["saved_at"] = config.now_iso()
        else:
            updated = schedule.make_schedule(
                payload.get("active_days"),
                payload.get("start_time") or "09:00",
                payload.get("end_time") or "17:00",
                payload.get("timezone") or "local",
            )
            updated["saved_at"] = config.now_iso()
        cfg["schedule"] = updated

    config.update_config(change)
    return build_state()


def _set_workspace_paused(query: str, paused: bool) -> None:
    def change(cfg: dict[str, Any]) -> None:
        _, workspace = config.find_workspace(cfg, query)
        workspace["paused"] = paused
        if paused:
            workspace["paused_at"] = config.now_iso()
        else:
            workspace.pop("paused_at", None)

    config.update_config(change)


def set_pause(payload: dict[str, Any]) -> dict[str, Any]:
    workspace_query = str(payload.get("workspace") or "").strip()
    duration = str(payload.get("duration") or "").strip()
    if workspace_query:
        if duration:
            raise config.ConfigError("a workspace pause lasts until resume; leave out the duration")
        _set_workspace_paused(workspace_query, True)
        return build_state()
    until = config.now_plus(duration) if duration else None
    config.write_pause(until)
    return build_state()


def set_resume(payload: dict[str, Any]) -> dict[str, Any]:
    workspace_query = str(payload.get("workspace") or "").strip()
    if workspace_query:
        _set_workspace_paused(workspace_query, False)
        return build_state()
    # Only the global pause: a workspace paused on its own stays paused
    # until it is resumed on its own.
    config.clear_pause()
    return build_state()


def set_stay(payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get("cancel"):
        config.clear_stay()
        return build_state()
    until = str(payload.get("until") or "").strip()
    if until:
        config.write_stay(config.parse_until(until))
        return build_state()
    duration = str(payload.get("duration") or "").strip()
    if not duration:
        raise config.ConfigError("send a duration (like 2h) or an until time")
    config.write_stay(config.now_plus(duration))
    return build_state()


def verify_tokens(xoxc: str, xoxd: str) -> dict[str, Any]:
    """Check a token pair with Slack's auth.test; raise ConfigError if refused."""
    if not xoxc.startswith("xoxc-"):
        raise config.ConfigError("the xoxc token must start with 'xoxc-'")
    if not xoxd.startswith("xoxd-"):
        raise config.ConfigError("the xoxd cookie must start with 'xoxd-'")
    try:
        return SlackClient(xoxc, xoxd).auth_test()
    except SlackAPIError as exc:
        if exc.token_invalid:
            raise config.ConfigError(
                "Slack rejected these tokens; capture both values again", code="slack_auth_rejected"
            ) from None
        info = errors.explain(exc)
        raise config.ConfigError(errors.summary(info), code=info["code"]) from None
    except Exception as exc:
        # The words come from the error catalogue, never from the exception,
        # so no token can reach the message.
        info = errors.explain(exc)
        raise config.ConfigError(errors.summary(info), code=info["code"]) from None


def add_workspace(payload: dict[str, Any]) -> dict[str, Any]:
    xoxc = config.clean_xoxc(str(payload.get("xoxc") or ""))
    xoxd = config.clean_xoxd(str(payload.get("xoxd") or ""))
    # Verify before taking the config lock: auth.test is a network call.
    identity = verify_tokens(xoxc, xoxd)
    name = str(payload.get("name") or "").strip()
    workspace = config.update_config(
        lambda cfg: config.upsert_workspace(cfg, identity, xoxc, xoxd, name)
    )
    return {"ok": True, "team_id": workspace["team_id"], "name": workspace["name"], "state": build_state()}


def remove_workspace(query: str) -> dict[str, Any]:
    def change(cfg: dict[str, Any]) -> dict[str, Any]:
        index, workspace = config.find_workspace(cfg, query)
        del cfg["workspaces"][index]
        return workspace

    workspace = config.update_config(change)
    return {"ok": True, "removed": workspace.get("name") or query, "state": build_state()}


# -------------------------------------------------------------------- handler


# Request lines from the control page. _activity leaves them out.
WEB_LOG_NAME = "web"
WEB_LOGGER = logging.getLogger("sg_local.web")
# Set by the daemon once its logging is ready (sg_local.daemon.main).
LOG_TO_DAEMON = False

# The query part of a request line, as http.server writes it in log lines.
_QUERY_RE = re.compile(r"\?[^\s\"]*")


class Handler(BaseHTTPRequestHandler):
    server_version = "Stillgreen"
    sys_version = ""
    # Applied to the socket: a slow or half-sent request cannot hold a thread.
    timeout = REQUEST_TIMEOUT

    def log_request(self, code: Any = "-", size: Any = "-") -> None:
        # The pages ask for the state every few seconds. Writing a line for
        # each answer that went well fills the log and pushes the real events
        # out of the activity list, so only refusals and failures are written.
        try:
            failed = int(code) >= 400
        except (TypeError, ValueError):
            failed = True
        if failed:
            super().log_request(code, size)

    def log_message(self, fmt: str, *args: Any) -> None:
        # Never let a token or query string reach a platform log: the query
        # can hold the open key (see open_key).
        text = redact(_QUERY_RE.sub("", fmt % args))
        if LOG_TO_DAEMON:
            # Through the daemon's log handler, so the line lands in the
            # current log file and counts toward its size limit. A plain
            # print would keep writing to a log file that was rotated away.
            WEB_LOGGER.info("[%s] %s", WEB_LOG_NAME, text)
        else:
            print(f"[web] {text}")

    # ---------------------------------------------------------------- headers

    def _cors(self, *, any_origin: bool = False) -> None:
        origin = self.headers.get("Origin")
        if origin and (any_origin or origin_allowed(origin)):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Access-Control-Max-Age", "600")

    def _json(self, payload: Any, status: int = 200, *, any_origin: bool = False) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self._cors(any_origin=any_origin)
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status: int, message: str, code: str = "unknown", **extra: Any) -> None:
        # "error" keeps the short text older pages show; "error_code" and
        # "error_info" carry the plain-English catalogue entry (sg_local.errors).
        info = errors.entry(code)
        if code == "invalid_input":
            info = {**info, "message": redact(message)}
        payload = {"ok": False, "error": redact(message), "error_code": info["code"], "error_info": info}
        self._json(payload, status, **extra)

    def _text(self, body: str, filename: str) -> None:
        raw = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self._cors()
        if self.headers.get("Origin"):
            self.send_header("Access-Control-Expose-Headers", "Content-Disposition")
        self.end_headers()
        self.wfile.write(raw)

    def _static(self, name: str, content_type: str, *, page: bool = False, body: str | None = None) -> None:
        # No CORS headers here: the control page holds the access code and must
        # never be readable from another origin.
        raw = (body if body is not None else _static_file(name)).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if page:
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
            )
            self.send_header("Referrer-Policy", "no-referrer")
        else:
            # Revalidate every time: after an update, an old app.js from the
            # browser cache with the new page would leave the page blank.
            self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(raw)

    # ------------------------------------------------------------------- auth

    def _authorized(self) -> bool:
        code = load_code(create=False)
        header = self.headers.get("Authorization", "")
        if not code or not header.lower().startswith("bearer "):
            return False
        supplied = header[7:].strip()
        try:
            # HTTP headers arrive as latin-1; undo that for a UTF-8 value.
            supplied = supplied.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
        supplied = normalize_code(supplied)
        # Compare bytes: compare_digest refuses non-ASCII str input.
        return bool(supplied) and hmac.compare_digest(
            supplied.encode("utf-8"), normalize_code(code).encode("utf-8")
        )

    def _body(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        if length > MAX_BODY:
            raise config.ConfigError("request body is too large")
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise config.ConfigError("request body must be JSON") from None
        if not isinstance(payload, dict):
            raise config.ConfigError("request body must be a JSON object")
        return payload

    def _host_ok(self) -> bool:
        if host_allowed(self.headers.get("Host"), self.server.server_address[0]):
            return True
        self._error(HTTPStatus.MISDIRECTED_REQUEST, "unknown host name", "host_not_allowed")
        return False

    def _guard(self) -> bool:
        # The control page calls its own server, and browsers send its Origin
        # on POST and DELETE. That is always allowed: the Host check has
        # already confirmed this is our own name.
        if not self._same_origin() and not origin_allowed(self.headers.get("Origin")):
            # Readable by that origin so the dashboard can explain the fix;
            # the response carries no data.
            self._error(
                HTTPStatus.FORBIDDEN,
                "origin is not allowed; add it to SG_LOCAL_WEB_ORIGIN on the daemon",
                "origin_not_allowed",
                any_origin=True,
            )
            return False
        client = client_key(self.client_address[0], self.headers)
        if THROTTLE.blocked(client):
            self._error(HTTPStatus.TOO_MANY_REQUESTS, "too many wrong access codes; wait a minute", "too_many_attempts")
            return False
        if not self._authorized():
            THROTTLE.fail(client)
            self._error(HTTPStatus.UNAUTHORIZED, "access code is required", "access_code_wrong")
            return False
        return True

    def _run(self, action: Any) -> None:
        try:
            self._json(action())
        except config.ConfigError as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc), errors.explain(exc)["code"])
        except Exception as exc:
            # A raw exception means little to a person; send the catalogue's words.
            info = errors.explain(exc)
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, errors.summary(info), info["code"])

    # -------------------------------------------------------------------- GET

    def do_OPTIONS(self) -> None:  # noqa: N802
        if not self._host_ok():
            return
        self.send_response(HTTPStatus.NO_CONTENT)
        if urlparse(self.path).path.startswith("/api/"):
            # Let every preflight through; _guard then refuses unknown
            # origins with a readable 403 instead of an opaque network error.
            self._cors(any_origin=True)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if not self._host_ok():
            return
        path = urlparse(self.path).path
        if path in {"/", "/connect"}:
            embed = self._embed_code()
            self._static("index.html", "text/html; charset=utf-8", page=True,
                         body=render_page(load_code() if embed else "", embed))
        elif path in {"/tokens.css", "/ui.css", "/app.css"}:
            # tokens.css (design tokens) and ui.css (shared components) load
            # before app.css; see docs/design-system.md.
            self._static(path[1:], "text/css; charset=utf-8")
        elif path == "/app.js":
            self._static("app.js", "text/javascript; charset=utf-8")
        elif path == "/favicon.svg":
            self._static("favicon.svg", "image/svg+xml")
        elif path == "/api/health":
            pid, _ = state.live_runtime()
            self._json(
                {
                    "ok": True,
                    "app": "stillgreen",
                    "version": __version__,
                    "daemon": bool(pid),
                    "auth": "bridge-code",
                    # Which program answers, so `sg-local web` can tell an
                    # older Stillgreen still holding the port from its own.
                    "pid": os.getpid(),
                    "build": state.build_id(),
                }
            )
        elif path == "/api/state":
            if self._guard():
                self._run(build_state)
        elif path == "/api/diagnostics":
            if self._guard():
                max_age = self._diagnostics_age()
                try:
                    result = diagnostics.cached_checks(max_age=max_age)
                except diagnostics.DiagnosticsBusy:
                    self._busy()
                    return
                self._run(lambda: result)
        elif path == "/api/diagnostics/report":
            if self._guard():
                try:
                    # Reuse the run the page just showed; never start a second one.
                    report = diagnostics.report_text(diagnostics.cached_checks())
                except diagnostics.DiagnosticsBusy:
                    self._busy()
                    return
                except Exception as exc:
                    info = errors.explain(exc)
                    self._error(HTTPStatus.INTERNAL_SERVER_ERROR, errors.summary(info), info["code"])
                    return
                self._text(report, "stillgreen-diagnostics.txt")
        else:
            self._error(HTTPStatus.NOT_FOUND, "not found", "not_found")

    # ------------------------------------------------------------------- POST

    def do_POST(self) -> None:  # noqa: N802
        if not self._host_ok():
            return
        path = urlparse(self.path).path
        if not path.startswith("/api/"):
            self._error(HTTPStatus.NOT_FOUND, "not found", "not_found")
            return
        if not self._guard():
            return
        routes = {
            "/api/schedule": update_schedule,
            "/api/pause": set_pause,
            "/api/resume": set_resume,
            "/api/stay": set_stay,
            "/api/workspaces": add_workspace,
        }
        if path == "/api/code/rotate":
            # Browsers may rotate only from the local page itself.
            if self.headers.get("Origin") and not self._same_origin():
                self._error(HTTPStatus.FORBIDDEN, "rotate the code from the local page", "origin_not_allowed")
                return
            self._run(lambda: {"ok": True, "code": rotate_code()})
        elif path in routes:
            self._run(lambda: routes[path](self._body()))
        else:
            self._error(HTTPStatus.NOT_FOUND, "not found", "not_found")

    # ----------------------------------------------------------------- DELETE

    def do_DELETE(self) -> None:  # noqa: N802
        if not self._host_ok():
            return
        path = urlparse(self.path).path
        if not path.startswith("/api/"):
            self._error(HTTPStatus.NOT_FOUND, "not found", "not_found")
            return
        if not self._guard():
            return
        match = re.fullmatch(r"/api/workspaces/([^/]+)/?", path)
        if not match:
            self._error(HTTPStatus.NOT_FOUND, "not found", "not_found")
            return
        self._run(lambda: remove_workspace(unquote(match.group(1))))

    # ------------------------------------------------------------------ misc

    def _diagnostics_age(self) -> float:
        """How old a cached diagnostics result may be. ?fresh=1 (the "Check
        again" button) asks for a new run, but never more than one every few
        seconds."""
        query = parse_qs(urlparse(self.path).query)
        if (query.get("fresh") or [""])[0] in {"1", "true", "yes"}:
            return diagnostics.FRESH_SECONDS
        return diagnostics.CACHE_SECONDS

    def _busy(self) -> None:
        self._error(HTTPStatus.TOO_MANY_REQUESTS, "diagnostics are already running; try again soon", "diagnostics_busy")

    def _same_origin(self) -> bool:
        origin = (self.headers.get("Origin") or "").rstrip("/")
        host = self.headers.get("Host") or ""
        return bool(origin) and origin in {f"http://{host}", f"https://{host}"}

    def _embed_code(self) -> bool:
        """Put the code in the page only for a direct visit on this machine
        that carries this user's open key (``?k=``, see ``open_key``)."""
        if os.environ.get("SG_LOCAL_EMBED_CODE", "auto").lower() in {"0", "false", "no"}:
            return False
        if self.server.server_address[0] not in LOOPBACK_HOSTS:
            return False
        if self.headers.get("X-Forwarded-For") or self.headers.get("Forwarded"):
            return False  # reached through a proxy or tunnel
        host = (urlsplit(f"//{self.headers.get('Host') or ''}").hostname or "").lower()
        if host not in LOOPBACK_HOSTS:
            return False
        supplied = (parse_qs(urlparse(self.path).query).get("k") or [""])[0]
        return bool(supplied) and hmac.compare_digest(supplied.encode("utf-8"), open_key().encode("utf-8"))


# ---------------------------------------------------------------------- server


class ControlServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class ControlServer6(ControlServer):
    address_family = socket.AF_INET6


def make_server(host: str, port: int) -> ControlServer:
    server_class = ControlServer6 if ":" in host else ControlServer
    return server_class((host, port), Handler)


def start_background(host: str = "127.0.0.1", port: int = DEFAULT_PORT) -> ControlServer:
    """Serve on a daemon thread; used by the presence daemon itself."""
    server = make_server(host, port)
    thread = threading.Thread(target=server.serve_forever, name="control-server", daemon=True)
    thread.start()
    return server


def code_line(code: str) -> str:
    """The "Access code" line for the terminal. The code itself is shown only
    in a real terminal: when the output is captured (a script, a log file or
    an AI assistant running the command) it would be copied somewhere that
    the user does not control."""
    if sys.stdout.isatty():
        return f"Access code: {code}"
    return (
        "Access code: not shown here, because this is not a terminal. It is on the "
        "control page, or run this yourself: sg-local web --show-code"
    )


def serve(host: str = "127.0.0.1", port: int = DEFAULT_PORT) -> None:
    server = make_server(host, port)
    display_host = "127.0.0.1" if host in WILDCARD_HOSTS else host
    if ":" in display_host:
        display_host = f"[{display_host}]"
    print(f"Stillgreen control page: http://{display_host}:{port}")
    if host in LOOPBACK_HOSTS:
        print(code_line(load_code()))
    else:
        print("The access code is not printed here; read it with: sg-local web --show-code")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


# ------------------------------------------------------------------ local page


@lru_cache(maxsize=None)
def _static_file(name: str) -> str:
    return (resources.files(__package__) / "static" / name).read_text(encoding="utf-8")


def render_page(code: str, embed: bool) -> str:
    bootstrap = json.dumps({"code": code, "embed": embed}).replace("<", "\\u003c")
    return _static_file("index.html").replace("__BOOTSTRAP__", bootstrap)
