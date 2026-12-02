"""Configuration, paths, and small utilities for slack-green-local.

Everything sensitive lives under the user's home directory:
  ~/.config/slack-green-local/config.json  (mode 0600)
  ~/.local/state/slack-green-local/        (runtime state and logs)

No values are sent anywhere except Slack itself.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import stat
import sys
import tempfile
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

APP_NAME = "slack-green-local"
# True in the single-file build (packaging/build-onefile.sh, made with
# PyInstaller). There the program is one file, not a folder of Python code.
FROZEN = bool(getattr(sys, "frozen", False))
# The Stillgreen program: the source folder, or the single file.
PROGRAM_PATH = Path(sys.executable).resolve() if FROZEN else Path(__file__).resolve().parent.parent
# The folder the program is in (for the single file, the folder it sits in).
PROJECT_ROOT = PROGRAM_PATH.parent if FROZEN else PROGRAM_PATH


def self_command(module: str, executable: str | None = None) -> list[str]:
    """The command that runs one of Stillgreen's modules, such as the daemon.

    From source this is ``python -m <module>``. The single-file build has no
    ``-m``: its entry point (packaging/stillgreen_entry.py) reads the module
    name as its first argument. Both keep the module name in the command line,
    which is how state.py recognises a running daemon.
    """
    program = executable or sys.executable
    if FROZEN:
        return [program, module]
    return [program, "-m", module]


def _env_path(name: str, default: Path) -> Path:
    value = os.environ.get(name)
    return Path(value).expanduser() if value else default


CONFIG_DIR = _env_path("SG_LOCAL_CONFIG_DIR", Path.home() / ".config" / APP_NAME)
STATE_DIR = _env_path("SG_LOCAL_STATE_DIR", Path.home() / ".local" / "state" / APP_NAME)

CONFIG_PATH = CONFIG_DIR / "config.json"
STATE_PATH = STATE_DIR / "state.json"
PID_PATH = STATE_DIR / "daemon.pid"
LOCK_PATH = STATE_DIR / "daemon.lock"
LOG_PATH = STATE_DIR / "daemon.log"
PAUSE_PATH = STATE_DIR / "pause.json"
STAY_PATH = STATE_DIR / "stay.json"

DAY_NAMES = [
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
]

DEFAULT_SCHEDULE: dict[str, Any] = {
    "mode": "always",
    "active_days": list(DAY_NAMES[:5]),
    "start_time": "09:00",
    "end_time": "17:00",
    "timezone": "local",
}


class ConfigError(Exception):
    """Raised for invalid configuration or user input.

    ``code`` is an optional error-catalogue code (see sg_local.errors) when
    the problem is one the catalogue explains, for example
    ``slack_auth_rejected`` when Slack refuses tokens being added.
    """

    def __init__(self, message: str = "", code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_iso(value: str) -> datetime:
    """``datetime.fromisoformat`` that also reads a trailing ``Z``.

    Browsers send times like ``2026-10-31T21:00:00.000Z``; Python before
    3.11 cannot read the ``Z``. Raises ValueError for text that is not a time.
    """
    text = str(value).strip()
    if text[-1:] in {"Z", "z"}:
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def default_config() -> dict[str, Any]:
    return {
        "version": 1,
        "schedule": dict(DEFAULT_SCHEDULE),
        "workspaces": [],
    }


def ensure_dirs() -> None:
    for path in (CONFIG_DIR, STATE_DIR):
        path.mkdir(parents=True, exist_ok=True)
        info = os.lstat(path)
        # Secrets are written here, so refuse a folder another user controls.
        if stat.S_ISLNK(info.st_mode):
            raise ConfigError(f"{path} is a symbolic link; point it at a real folder")
        if info.st_uid != os.getuid():
            raise ConfigError(f"{path} is owned by another user; choose a folder you own")
        if stat.S_IMODE(info.st_mode) != 0o700:
            path.chmod(0o700)


def atomic_write(path: Path, data: str, mode: int = 0o600) -> None:
    """Write text atomically and set restrictive permissions before renaming."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    tmp = Path(tmp_name)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def load_config(path: Path | None = None) -> dict[str, Any]:
    path = path or CONFIG_PATH
    if not path.exists():
        return default_config()

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"Cannot read {path}: {exc}") from None

    if not isinstance(raw, dict):
        raise ConfigError(f"{path} must contain a JSON object")

    config = default_config()
    config["version"] = raw.get("version", 1)

    schedule = dict(DEFAULT_SCHEDULE)
    if isinstance(raw.get("schedule"), dict):
        schedule.update(raw["schedule"])
    config["schedule"] = schedule

    workspaces = raw.get("workspaces")
    if isinstance(workspaces, list):
        config["workspaces"] = [w for w in workspaces if isinstance(w, dict)]
    else:
        config["workspaces"] = []

    return config


def save_config(config: dict[str, Any], path: Path | None = None) -> None:
    ensure_dirs()
    path = path or CONFIG_PATH
    atomic_write(path, json.dumps(config, indent=2, sort_keys=False) + "\n")


@contextlib.contextmanager
def config_lock() -> Iterator[None]:
    """Serialise config read-modify-write across threads and processes."""
    ensure_dirs()
    fd = os.open(CONFIG_DIR / ".config.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def update_config(change: Callable[[dict[str, Any]], Any]) -> Any:
    """Load the config, apply ``change`` and save it, all under the lock.

    Raises ConfigError when the file cannot be read, so a damaged config is
    never replaced with defaults.
    """
    with config_lock():
        cfg = load_config()
        result = change(cfg)
        save_config(cfg)
        return result


def clean_xoxc(value: str) -> str:
    text = (value or "").strip().strip('"').strip("'")
    if text.lower().startswith("authorization:"):
        text = text.split(":", 1)[1].strip()
    if text.lower().startswith("bearer "):
        text = text[7:].strip()
    match = re.search(r"xoxc-[A-Za-z0-9._%+\-]+", text)
    if match:
        text = match.group(0)
    return text.strip().strip('"').strip("'")


def clean_xoxd(value: str) -> str:
    text = (value or "").strip().strip('"').strip("'")
    if text.lower().startswith("cookie:"):
        text = text.split(":", 1)[1].strip()
    match = re.search(r"(?:^|;\s*)d=([^;]+)", text)
    if match:
        text = match.group(1).strip()
    match = re.search(r"xoxd-[A-Za-z0-9._%+\-]+", text)
    if match:
        text = match.group(0)
    return text.strip().strip('"').strip("'")


def validate_workspace(workspace: dict[str, Any]) -> tuple[bool, str]:
    for field in ("name", "team_id", "user_id", "xoxc", "xoxd"):
        if not isinstance(workspace.get(field), str) or not workspace[field].strip():
            return False, f"workspace field {field!r} is missing"
    if not workspace["xoxc"].startswith("xoxc-"):
        return False, "xoxc token should start with 'xoxc-'"
    if not workspace["xoxd"].startswith("xoxd-"):
        return False, "xoxd cookie should start with 'xoxd-'"
    return True, ""


def workspace_key(workspace: dict[str, Any]) -> str:
    return str(workspace.get("team_id") or workspace.get("name") or "unknown")


def find_workspace(cfg: dict[str, Any], query: str) -> tuple[int, dict[str, Any]]:
    """Find a workspace by team ID, then by name (case-insensitive)."""
    text = (query or "").strip().lower()
    workspaces = cfg.get("workspaces", [])
    for index, workspace in enumerate(workspaces):
        if isinstance(workspace, dict) and str(workspace.get("team_id", "")).lower() == text:
            return index, workspace
    matches = [
        (index, workspace)
        for index, workspace in enumerate(workspaces)
        if isinstance(workspace, dict) and str(workspace.get("name", "")).lower() == text
    ]
    if len(matches) > 1:
        raise ConfigError(f"workspace name {query!r} is ambiguous; use the team ID")
    if not matches:
        raise ConfigError(f"no workspace matches {query!r}")
    return matches[0]


def upsert_workspace(
    cfg: dict[str, Any], identity: dict[str, Any], xoxc: str, xoxd: str, name: str = ""
) -> dict[str, Any]:
    """Add or replace the workspace for a verified ``auth.test`` identity."""
    team_id = str(identity.get("team_id") or "")
    user_id = str(identity.get("user_id") or "")
    if not team_id or not user_id:
        raise ConfigError("Slack did not return a team and user identity")
    workspace = {
        "name": name or str(identity.get("team") or identity.get("url") or team_id),
        "team_id": team_id,
        "user_id": user_id,
        "xoxc": xoxc,
        "xoxd": xoxd,
        "added_at": now_iso(),
        # Changes on every successful verification, so the daemon retries
        # tokens it had marked as rejected even when they are unchanged.
        "verified_at": now_iso(),
    }
    workspaces = cfg.setdefault("workspaces", [])
    for index, existing in enumerate(workspaces):
        if isinstance(existing, dict) and str(existing.get("team_id")) == team_id:
            workspace["added_at"] = existing.get("added_at") or workspace["added_at"]
            workspace["paused"] = bool(existing.get("paused"))
            workspaces[index] = workspace
            break
    else:
        workspaces.append(workspace)
    return workspace


MAX_DURATION = timedelta(days=366)


def parse_duration(value: str) -> timedelta:
    """Parse 30m, 2h, 1d, 1w (and seconds)."""
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([smhdw])\s*", value or "", re.I)
    if not match:
        raise ConfigError("Use a duration like 30m, 2h, 1d, or 1w")
    amount = float(match.group(1))
    unit = match.group(2).lower()
    seconds = amount * {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[unit]
    if seconds <= 0:
        raise ConfigError("Duration must be greater than zero")
    if seconds > MAX_DURATION.total_seconds():
        raise ConfigError("Duration must be at most one year")
    return timedelta(seconds=seconds)


def now_plus(duration: str) -> datetime:
    """The UTC time ``duration`` (like 30m or 2h) from now."""
    return datetime.now(timezone.utc) + parse_duration(duration)


def parse_until(value: str) -> datetime:
    """A future moment, given as an ISO time with offset or as HH:MM today.

    HH:MM uses this machine's clock, so callers in another timezone (the
    dashboard talking to a cloud server) should send a full ISO time.
    """
    text = (value or "").strip()
    clock = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", text)
    try:
        if clock:
            now = datetime.now().astimezone()
            moment = now.replace(hour=int(clock.group(1)), minute=int(clock.group(2)), second=0, microsecond=0)
            if moment <= now:
                # 01:00 picked at 23:00 means tonight, after midnight.
                moment += timedelta(days=1)
        else:
            moment = parse_iso(text)
    except ValueError:
        raise ConfigError("Use a time like 17:00 or 2026-10-31T17:00:00-04:00") from None
    if moment.tzinfo is None:
        raise ConfigError("Include the timezone offset, for example 2026-10-31T17:00:00-04:00")
    now_utc = datetime.now(timezone.utc)
    if moment <= now_utc:
        raise ConfigError("That time has already passed today")
    if moment - now_utc > MAX_DURATION:
        raise ConfigError("Pick a time within the next year")
    return moment.astimezone(timezone.utc)


def _read_timestamped(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    until = payload.get("until")
    if until:
        try:
            deadline = parse_iso(str(until))
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=timezone.utc)
            # Expired files read as absent. They are not deleted here: a
            # writer may have just replaced the file with a new pause/stay.
            if deadline <= datetime.now(timezone.utc):
                return None
        except ValueError:
            return None
    return payload


def write_pause(until: datetime | None) -> None:
    ensure_dirs()
    payload = {
        "until": until.astimezone(timezone.utc).isoformat(timespec="seconds") if until else None,
        "created_at": now_iso(),
    }
    atomic_write(PAUSE_PATH, json.dumps(payload) + "\n")


def read_pause() -> dict[str, Any] | None:
    return _read_timestamped(PAUSE_PATH)


def clear_pause() -> None:
    PAUSE_PATH.unlink(missing_ok=True)


def write_stay(until: datetime) -> None:
    ensure_dirs()
    payload = {
        "until": until.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "created_at": now_iso(),
    }
    atomic_write(STAY_PATH, json.dumps(payload) + "\n")


def read_stay() -> dict[str, Any] | None:
    return _read_timestamped(STAY_PATH)


def clear_stay() -> None:
    STAY_PATH.unlink(missing_ok=True)
