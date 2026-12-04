"""Full-screen terminal view for a bare `sg-local` (keyboard-driven, like a TUI).

It shows what `sg-local status` says, refreshed every two seconds, and runs
the normal commands on single keys. Each key goes through cli.main, so the
rules are exactly the same as typing the command; its first line of output
becomes the message at the bottom.
"""
from __future__ import annotations

import curses
import io
import os
import sys
from contextlib import redirect_stderr, redirect_stdout
from typing import Callable

REFRESH_MS = 2000

# key, label, command (None = handled here)
KEYS: list[tuple[str, str, list[str] | None]] = [
    ("o", "open page", ["web", "--daemon", "--open"]),
    ("s", "start/stop", None),
    ("p", "pause 1h", ["pause", "--for", "1h"]),
    ("P", "pause", ["pause"]),
    ("r", "resume", ["resume"]),
    ("k", "keep on 1h", ["stay", "1h"]),
    ("x", "stop keep on", ["stay", "--cancel"]),
    ("d", "doctor", None),
    ("q", "quit", None),
]


def run(main: Callable[[list[str]], int], running: Callable[[], object], version: str) -> int:
    """Start the full screen. `main` is cli.main; `running` says if the daemon runs."""
    return curses.wrapper(lambda screen: _loop(screen, main, running, version))


def capture(main: Callable[[list[str]], int], argv: list[str]) -> tuple[int, list[str]]:
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(out):
        code = main(argv)
    return code, [line for line in out.getvalue().splitlines() if line.strip()]


def _loop(screen, main, running, version) -> int:
    curses.curs_set(0)
    screen.timeout(REFRESH_MS)
    green = dim = 0
    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_GREEN, -1)
        green = curses.color_pair(1)
        dim = curses.A_DIM
    message = "Press a key. Status refreshes every 2 seconds."
    while True:
        _, status = capture(main, ["status"])
        _draw(screen, status, message, version, bool(running()), green, dim)
        try:
            key = screen.get_wch()
        except curses.error:
            continue  # timeout: refresh
        if key in ("q", "\x1b", "\x03"):
            return 0
        if key == curses.KEY_RESIZE:
            continue
        if key == "d":
            curses.endwin()
            print()
            main(["doctor"])
            input("\nPress Enter to go back. ")
            screen.refresh()
            message = "Doctor finished."
            continue
        command = next((c for k, _, c in KEYS if k == key), None)
        if key == "s":
            command = ["stop"] if running() else ["start"]
        if command:
            message = "Working..."
            _draw(screen, status, message, version, bool(running()), green, dim)
            code, lines = capture(main, command)
            message = (lines[0] if lines else "Done.") if code == 0 else "Problem: " + (lines[-1] if lines else "it failed")


def _draw(screen, status, message, version, on, green, dim) -> None:
    screen.erase()
    height, width = screen.getmaxyx()

    def put(y: int, x: int, text: str, attr: int = 0) -> None:
        if 0 <= y < height and x < width:
            try:
                screen.addnstr(y, x, text, max(width - x - 1, 0), attr)
            except curses.error:
                pass

    put(1, 2, "Stillgreen", curses.A_BOLD | green)
    put(1, 13, version, dim)
    put(2, 2, ("● running" if on else "○ not running"), green if on else dim)

    y = 4
    for line in status[: max(height - 11, 0)]:
        key, sep, rest = line.partition(":")
        if sep and not line.startswith(" ") and len(key) < 14:
            put(y, 2, key, dim)
            put(y, 14, rest.strip())
        else:
            put(y, 2, line)
        y += 1

    # Key hints wrap onto as many bottom rows as the width needs.
    rows: list[list[tuple[str, str]]] = [[]]
    x = 2
    for key, label, _ in KEYS:
        size = len(key) + len(label) + 4
        if x + size > width and rows[-1]:
            rows.append([])
            x = 2
        rows[-1].append((key, label))
        x += size
    top = height - len(rows)
    put(top - 2, 2, "─" * max(width - 5, 0), dim)
    put(top - 1, 2, "› " + message)
    for i, row in enumerate(rows):
        x = 2
        for key, label in row:
            put(top + i, x, key, curses.A_BOLD | green)
            put(top + i, x + len(key) + 1, label, dim)
            x += len(key) + len(label) + 4


def wanted() -> bool:
    """Full screen only in a real terminal; pipes, CI and dumb terminals get plain text."""
    return (
        sys.stdin.isatty()
        and sys.stdout.isatty()
        and os.environ.get("TERM", "dumb") != "dumb"
        and not os.environ.get("SG_LOCAL_NO_TUI")
    )
