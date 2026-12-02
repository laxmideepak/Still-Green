"""Turn the daemon's activity lines into something a person can read at a glance.

The log writes one line per step. A normal reconnect is four or five lines
("Slack showed you as away", "Reconnecting", "Connected", "Slack confirmed the
connection", "Slack shows you as active"). Read as a list, that looks like a lot
went wrong when nothing did.

This module gives the control page and the web dashboard two things:

* ``feed``: the activity, newest first, with each reconnect folded into one
  item that keeps its steps, e.g. "Fixed a short away. Back in 41 s".
* ``today``: today's timeline per workspace (active, short gaps, off) and a
  few numbers for the summary at the top of the card.

Both are built from the same entries ``web._activity`` sends, so the words stay
the same. Each entry needs ``dt`` (an aware datetime) plus the usual fields.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any, Iterable

# A reconnect starts with one of these lines (lower case, from sg_local/slack.py).
_AWAY = re.compile(r"^presence is (\S+); reconnecting", re.I)
_DROPPED = re.compile(
    r"^(websocket closed|websocket connection failed|websocket reader error|websocket handshake failed"
    r"|connection failed; retrying|connection lasted|ping failed|tickle failed)",
    re.I,
)
_SLACK_ASKED = re.compile(r"^slack asked the client to reconnect", re.I)
_RESET = re.compile(r"^reconnecting to reset presence", re.I)
# Steps that belong to an open reconnect.
_STEP = re.compile(
    r"^(connected to slack websocket|received hello from slack|starting presence session"
    r"|presence session stopped \((?:reconnecting|error)\)|presence check failed)",
    re.I,
)
_HELLO = re.compile(r"^received hello from slack", re.I)
_ACTIVE = re.compile(r"^presence is active", re.I)
_MANUAL_AWAY = re.compile(r"^presence is manually away", re.I)
# Lines that mean a workspace is off on purpose (or signed out).
_WS_OFF = re.compile(r"^(presence session stopped|stopping session for)", re.I)
_REJECTED = re.compile(r"^tokens for (.+?) were rejected", re.I)
_STOPPING = re.compile(r"^stopping session for (.+?) \(", re.I)
_SLACK_REJECTED = re.compile(r"^slack rejected the", re.I)
_ALL_OFF = re.compile(
    r"^(mode: paused|mode: outside schedule|daemon started|daemon stopping|daemon shutting down|stopping \d+ session)",
    re.I,
)

_HEARTBEAT = re.compile(r"^presence still active", re.I)
# How often the daemon writes "presence still active" (sg_local/slack.py
# HEARTBEAT_INTERVAL). Silence for much longer than this, after a heartbeat
# was seen, means the daemon was not running: most often the computer slept.
HEARTBEAT_SECONDS = 900
STALE_SECONDS = 2.5 * HEARTBEAT_SECONDS

FEED_LIMIT = 40


def is_heartbeat(entry: dict[str, Any]) -> bool:
    """A "still active" line: used for the timeline, never listed."""
    return bool(_HEARTBEAT.match(entry["text"].strip()))


def _cause(text: str) -> str | None:
    if _AWAY.match(text) or _RESET.match(text):
        return "away"
    if _SLACK_ASKED.match(text):
        return "slack"
    if _DROPPED.match(text):
        return "dropped"
    return None


def _duration(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    if seconds < 60:
        return f"{seconds} s"
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes} min" if minutes else f"{hours} h"


# What started the reconnect, for one that never finished.
_TITLES = {
    "away": "Slack showed you as away",
    "dropped": "Connection dropped",
    "slack": "Slack asked for a fresh connection",
}


def _fixed(cause: str, seconds: float) -> str:
    took = _duration(seconds)
    if cause == "away":
        return f"Away for {took}, then fixed"
    if cause == "dropped":
        return f"Connection dropped for {took}"
    return f"Slack asked for a fresh connection. Back in {took}"


def _public(entry: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in entry.items() if key != "dt"}


def _episode(steps: list[dict[str, Any]], cause: str, ended: dict[str, Any] | None) -> dict[str, Any]:
    first = steps[0]
    item: dict[str, Any] = {
        "kind": "reconnect",
        "cause": cause,
        "workspace": first["workspace"],
        "date": first["date"],
        "time": first["time"],
        "at": first["at"],
        "end_at": ended["at"] if ended else None,
        "seconds": None,
        "ongoing": ended is None,
        "steps": [_public(step) for step in steps],
    }
    if ended is not None:
        seconds = (ended["dt"] - first["dt"]).total_seconds()
        item["seconds"] = int(round(seconds))
        item["summary"] = _fixed(cause, seconds)
        item["tone"] = "muted"
    else:
        item["summary"] = "Reconnecting to Slack"
        item["tone"] = "amber"
    return item


def build_feed(entries: Iterable[dict[str, Any]], limit: int = FEED_LIMIT) -> list[dict[str, Any]]:
    """Entries oldest first in, feed items newest first out."""
    items: list[dict[str, Any]] = []
    open_: dict[str, dict[str, Any]] = {}  # workspace -> {"cause", "steps", "index"}

    def close(workspace: str, ended: dict[str, Any] | None) -> None:
        current = open_.pop(workspace)
        items[current["index"]] = _episode(current["steps"], current["cause"], ended)

    def stop(workspace: str, last: dict[str, Any]) -> None:
        # Ended without being fixed: stopped, signed out, set away, restarted.
        current = open_.pop(workspace)
        current["steps"].append(last)
        item = _episode(current["steps"], current["cause"], None)
        item.update(ongoing=False, tone="muted", summary=_TITLES[current["cause"]], end_at=last["at"])
        items[current["index"]] = item

    for entry in entries:
        if is_heartbeat(entry):
            continue
        text = entry["text"].strip()
        workspace = entry["workspace"]
        if not workspace and _ALL_OFF.match(text):
            for name in list(open_):
                stop(name, entry)
        cause = _cause(text) if workspace else None
        current = open_.get(workspace) if workspace else None

        if current is not None:
            if cause is not None or _STEP.match(text):
                current["steps"].append(entry)
                if cause == "away":
                    current["cause"] = "away"
                # A dropped connection is fixed once Slack says hello again.
                # After an away, wait until Slack shows the person as active.
                if _HELLO.match(text) and current["cause"] != "away":
                    close(workspace, entry)
                else:
                    items[current["index"]] = _episode(current["steps"], current["cause"], None)
                continue
            if _ACTIVE.match(text):
                current["steps"].append(entry)
                close(workspace, entry)
                continue
            # Anything else (stopped, signed out, set away) ends it unfinished.
            # The line that ended it is shown on its own as well.
            stop(workspace, entry)

        if cause is not None:
            open_[workspace] = {"cause": cause, "steps": [entry], "index": len(items)}
            items.append(_episode([entry], cause, None))
            continue

        item = _public(entry)
        item["kind"] = "event"
        if _REJECTED.match(text) or _SLACK_REJECTED.match(text):
            item["tone"] = "red"
        items.append(item)

    items.reverse()
    return items[:limit]


# ------------------------------------------------------------------- today


def _set(timeline: dict[str, list[list[Any]]], workspace: str, state: str, at: datetime) -> None:
    segments = timeline.setdefault(workspace, [])
    if segments and segments[-1][2] == state:
        return
    if segments:
        segments[-1][1] = at
    segments.append([at, None, state])


def build_today(
    entries: Iterable[dict[str, Any]],
    workspaces: Iterable[str],
    now: datetime,
) -> dict[str, Any] | None:
    """Today's timeline per workspace, from entries oldest first.

    States: "active" (Slack showed the person as active), "gap" (Slack showed
    them away and Stillgreen was fixing it) and "off" (paused, stopped,
    signed out, outside the schedule, set away by the person, or silent for
    too long after a heartbeat, which most often means the computer slept).
    """
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    names = [name for name in workspaces if name]
    timeline: dict[str, list[list[Any]]] = {}

    # The last line seen per workspace, and whether this daemon run writes
    # heartbeats (older daemons don't, so their silence means nothing).
    last_seen: dict[str, datetime] = {}
    beats: set[str] = set()

    def check_silence(workspace: str, at: datetime) -> None:
        # Active, but no line for far longer than a heartbeat: the daemon was
        # not running (the computer slept). Show that time as off.
        segments = timeline.get(workspace)
        seen = last_seen.get(workspace)
        if workspace not in beats or not segments or seen is None or segments[-1][2] != "active":
            return
        if (at - seen).total_seconds() > STALE_SECONDS:
            _set(timeline, workspace, "off", seen + timedelta(seconds=HEARTBEAT_SECONDS))

    for entry in entries:
        at: datetime = entry["dt"]
        text = entry["text"].strip()
        workspace = entry["workspace"]
        if workspace:
            check_silence(workspace, at)
            last_seen[workspace] = at
            if _HEARTBEAT.match(text):
                beats.add(workspace)
                # Seen again after a silence: active from here on.
                _set(timeline, workspace, "active", at)
                continue
        elif re.match(r"^daemon started", text, re.I):
            beats.clear()
        named = _REJECTED.match(text) or _STOPPING.match(text)
        if named:
            if timeline.get(named.group(1)):
                _set(timeline, named.group(1), "off", at)
            continue
        if not workspace:
            if _ALL_OFF.match(text):
                for name in set(names) | set(timeline):
                    if timeline.get(name):
                        _set(timeline, name, "off", at)
            continue
        if _ACTIVE.match(text):
            _set(timeline, workspace, "active", at)
        elif _AWAY.match(text):
            _set(timeline, workspace, "gap", at)
        elif _MANUAL_AWAY.match(text) or _WS_OFF.match(text) or _SLACK_REJECTED.match(text):
            if timeline.get(workspace):
                _set(timeline, workspace, "off", at)

    for workspace in list(timeline):
        check_silence(workspace, now)

    rows = []
    gaps = 0
    longest = 0
    active_seconds = 0.0
    gap_seconds = 0.0
    earliest: datetime | None = None
    for name in names + sorted(set(timeline) - set(names)):
        clipped = []
        for begin, end, state in timeline.get(name, []):
            end = end or now
            if end <= start_of_day:
                continue
            begin = max(begin, start_of_day)
            if end <= begin:
                continue
            clipped.append({"from": begin.isoformat(timespec="seconds"), "to": end.isoformat(timespec="seconds"), "state": state})
            seconds = (end - begin).total_seconds()
            if state == "active":
                active_seconds += seconds
            elif state == "gap":
                gap_seconds += seconds
                gaps += 1
                longest = max(longest, int(round(seconds)))
            earliest = begin if earliest is None else min(earliest, begin)
        if clipped or name in names:
            rows.append({"workspace": name, "segments": clipped})

    if earliest is None:
        return None
    # The last state of each workspace, to tell an open gap from a fixed one.
    open_gaps = sum(1 for segs in timeline.values() if segs and segs[-1][2] == "gap")
    active_since = None
    for segs in timeline.values():
        if segs and segs[-1][2] == "active":
            since = max(segs[-1][0], start_of_day)
            active_since = since if active_since is None else min(active_since, since)
    tracked = active_seconds + gap_seconds
    return {
        "start": earliest.isoformat(timespec="seconds"),
        "end": now.isoformat(timespec="seconds"),
        "workspaces": rows,
        "active_seconds": int(round(active_seconds)),
        "gap_seconds": int(round(gap_seconds)),
        "active_percent": round(100 * active_seconds / tracked, 1) if tracked else None,
        "gaps": gaps,
        "gaps_fixed": gaps - open_gaps,
        "longest_gap_seconds": longest if gaps else None,
        "active_since": active_since.isoformat(timespec="seconds") if active_since else None,
    }


def dated(entry: dict[str, Any], date: str, clock: str) -> dict[str, Any] | None:
    """The entry with its ``dt``, or None when the time can't be read."""
    try:
        moment = datetime.strptime(f"{date} {clock}", "%Y-%m-%d %H:%M:%S").astimezone()
    except ValueError:
        return None
    return {**entry, "dt": moment}


__all__ = ["build_feed", "build_today", "dated", "is_heartbeat", "FEED_LIMIT", "HEARTBEAT_SECONDS"]
