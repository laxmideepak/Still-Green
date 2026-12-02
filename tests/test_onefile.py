"""The single-file build (packaging/build-onefile.sh) starts the daemon without ``python -m``."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

from sg_local import config, launchd, state

ROOT = Path(__file__).resolve().parent.parent


class SelfCommandTests(unittest.TestCase):
    def test_from_source_uses_python_dash_m(self) -> None:
        with mock.patch.object(config, "FROZEN", False):
            self.assertEqual(
                config.self_command(state.DAEMON_MARKER),
                [sys.executable, "-m", state.DAEMON_MARKER],
            )

    def test_single_file_passes_the_module_as_an_argument(self) -> None:
        with mock.patch.object(config, "FROZEN", True):
            command = config.self_command(state.DAEMON_MARKER, "/opt/stillgreen")
        self.assertEqual(command, ["/opt/stillgreen", state.DAEMON_MARKER])
        # state.py recognises a running daemon by this name in its command line.
        self.assertIn(state.DAEMON_MARKER, " ".join(command))

    def test_launchd_starts_the_single_file_daemon(self) -> None:
        with mock.patch.object(config, "FROZEN", True):
            plist = launchd.build_plist("/opt/stillgreen")
        self.assertEqual(plist["ProgramArguments"], ["/opt/stillgreen", "sg_local.daemon"])

    def test_single_file_build_id_follows_the_program_file(self) -> None:
        state.build_id.cache_clear()
        try:
            with mock.patch.object(config, "FROZEN", True), \
                    mock.patch.object(config, "PROGRAM_PATH", ROOT / "requirements.lock"):
                first = state.build_id()
                state.build_id.cache_clear()
                with mock.patch.object(config, "PROGRAM_PATH", ROOT / "requirements.in"):
                    second = state.build_id()
        finally:
            state.build_id.cache_clear()
        self.assertEqual(len(first), 16)
        self.assertNotEqual(first, second)

    def test_entry_point_uses_the_daemon_marker(self) -> None:
        entry = (ROOT / "packaging" / "stillgreen_entry.py").read_text(encoding="utf-8")
        self.assertIn("state.DAEMON_MARKER", entry)


if __name__ == "__main__":
    unittest.main()
