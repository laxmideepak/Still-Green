"""Tests for the command-line interface and the daemon's reconcile loop."""

from __future__ import annotations

import asyncio
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from sg_local import cli, config, daemon


def workspace(team: str = "T1", user: str = "U1", name: str = "Acme") -> dict:
    return {"name": name, "team_id": team, "user_id": user, "xoxc": f"xoxc-{team}", "xoxd": "xoxd-x"}


class TempConfig(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        config_dir, state_dir = root / "config", root / "state"
        patch = mock.patch.multiple(
            config,
            CONFIG_DIR=config_dir,
            STATE_DIR=state_dir,
            CONFIG_PATH=config_dir / "config.json",
            STATE_PATH=state_dir / "state.json",
            PID_PATH=state_dir / "daemon.pid",
            LOCK_PATH=state_dir / "daemon.lock",
            LOG_PATH=state_dir / "daemon.log",
            PAUSE_PATH=state_dir / "pause.json",
            STAY_PATH=state_dir / "stay.json",
        )
        patch.start()
        self.addCleanup(patch.stop)
        bridge = mock.patch.object(cli.web, "BRIDGE_PATH", config_dir / "bridge.json")
        bridge.start()
        self.addCleanup(bridge.stop)
        self.addCleanup(self.temp.cleanup)
        config.ensure_dirs()

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()


class CliTests(TempConfig):
    def test_pause_for_writes_a_timed_pause(self) -> None:
        code, out, _ = self.run_cli("pause", "--for", "1h")
        self.assertEqual(code, 0)
        self.assertIsNotNone(config.read_pause()["until"])
        self.assertIn("paused", out)

    def test_stay_until_today(self) -> None:
        from datetime import datetime, timedelta

        target = (datetime.now() + timedelta(minutes=30)).strftime("%H:%M")
        if target < datetime.now().strftime("%H:%M"):
            self.skipTest("too close to midnight to pick a later time today")
        code, out, err = self.run_cli("stay", "--until", target)
        self.assertEqual(code, 0, err)
        self.assertIsNotNone(config.read_stay())
        # A time that already passed today means that time tomorrow.
        earlier = (datetime.now() - timedelta(minutes=5)).strftime("%H:%M")
        self.assertEqual(self.run_cli("stay", "--until", earlier)[0], 0)
        until = config.parse_iso(config.read_stay()["until"])
        self.assertGreater(until - datetime.now(until.tzinfo), timedelta(hours=23))

    def test_pause_rejects_bad_and_huge_durations(self) -> None:
        for value in ("banana", "99999999w"):
            code, _, err = self.run_cli("pause", "--for", value)
            self.assertEqual(code, 2, err)
            self.assertIsNone(config.read_pause())

    def test_workspace_pause_cannot_have_a_duration(self) -> None:
        config.save_config({**config.default_config(), "workspaces": [workspace()]})
        code, _, _ = self.run_cli("pause", "--workspace", "Acme", "--for", "1h")
        self.assertEqual(code, 1)
        self.assertFalse(config.load_config()["workspaces"][0].get("paused"))

    def test_pause_and_resume_one_workspace(self) -> None:
        config.save_config({**config.default_config(), "workspaces": [workspace()]})
        self.assertEqual(self.run_cli("pause", "--workspace", "acme")[0], 0)
        self.assertTrue(config.load_config()["workspaces"][0]["paused"])
        code, out, _ = self.run_cli("resume", "--workspace", "T1")
        self.assertEqual(code, 0)
        self.assertIn("Resumed Acme", out)
        self.assertFalse(config.load_config()["workspaces"][0]["paused"])

    def test_ambiguous_name_is_refused(self) -> None:
        config.save_config(
            {**config.default_config(), "workspaces": [workspace("T1"), workspace("T2", "U2")]}
        )
        code, _, err = self.run_cli("remove", "Acme")
        self.assertEqual(code, 2)
        self.assertIn("ambiguous", err)
        self.assertEqual(len(config.load_config()["workspaces"]), 2)

    def test_schedule_set_and_always(self) -> None:
        code, _, _ = self.run_cli("schedule", "set", "--days", "mon-fri", "--start", "22:00", "--end", "06:00")
        self.assertEqual(code, 0)
        saved = config.load_config()["schedule"]
        self.assertEqual((saved["mode"], saved["start_time"], saved["end_time"]), ("scheduled", "22:00", "06:00"))
        self.assertEqual(self.run_cli("schedule", "always")[0], 0)
        self.assertEqual(config.load_config()["schedule"]["mode"], "always")

    def test_corrupt_config_is_reported_not_replaced(self) -> None:
        config.CONFIG_PATH.write_text("{not json", encoding="utf-8")
        code, _, err = self.run_cli("schedule", "always")
        self.assertEqual(code, 2)
        self.assertIn("Cannot read", err)
        self.assertEqual(config.CONFIG_PATH.read_text(encoding="utf-8"), "{not json")

    def test_add_keeps_added_at_and_pause_when_tokens_are_replaced(self) -> None:
        existing = {**workspace(), "paused": True, "added_at": "2026-01-01T00:00:00+00:00"}
        config.save_config({**config.default_config(), "workspaces": [existing]})
        identity = {"ok": True, "team_id": "T1", "user_id": "U1", "team": "Acme"}
        with mock.patch.object(cli.getpass, "getpass", side_effect=["xoxc-new", "xoxd-new"]), \
                mock.patch.object(cli.web, "verify_tokens", return_value=identity):
            code, out, _ = self.run_cli("add")
        self.assertEqual(code, 0)
        self.assertNotIn("xoxc-new", out)
        saved = config.load_config()["workspaces"][0]
        self.assertEqual(saved["xoxc"], "xoxc-new")
        self.assertTrue(saved["paused"])
        self.assertEqual(saved["added_at"], "2026-01-01T00:00:00+00:00")
        self.assertIn("verified_at", saved)

    def test_bad_port_env_only_affects_web(self) -> None:
        with mock.patch.dict(os.environ, {"SG_LOCAL_WEB_PORT": "abc"}):
            self.assertEqual(self.run_cli("list")[0], 0)
            code, _, err = self.run_cli("web")
            self.assertEqual(code, 2)
            self.assertIn("SG_LOCAL_WEB_PORT", err)

    def test_network_mode_refuses_a_port_the_daemon_serves(self) -> None:
        with mock.patch.dict(os.environ, {"SG_LOCAL_BRIDGE_CODE": "a-long-enough-random-code"}), \
                mock.patch.object(cli, "_control_page_up", return_value=True), \
                mock.patch.object(cli.web, "serve") as serve:
            code, _, err = self.run_cli("web", "--host", "0.0.0.0", "--port", "18799")
        self.assertEqual(code, 1)
        self.assertIn("already serves port 18799", err)
        serve.assert_not_called()

    def test_web_warns_when_the_daemon_rejects_the_printed_code(self) -> None:
        with mock.patch.object(cli, "_control_page_up", return_value=True), \
                mock.patch.object(cli, "_code_accepted", return_value=False):
            code, out, err = self.run_cli("web", "--port", "18799")
        self.assertEqual(code, 0)
        self.assertIn("Access code:", out)
        self.assertIn("does not accept this code", err)

    def test_web_shows_the_code_only_in_a_terminal(self) -> None:
        code = cli.web.load_code()
        with mock.patch.object(cli, "_control_page_up", return_value=True), \
                mock.patch.object(cli, "_code_accepted", return_value=True):
            _, captured, _ = self.run_cli("web", "--port", "18799")
        # Captured output (a script, or an AI assistant running the command).
        self.assertNotIn(code, captured)
        self.assertIn("sg-local web --show-code", captured)
        with mock.patch.object(cli.web.sys, "stdout") as terminal:
            terminal.isatty.return_value = True
            self.assertEqual(cli.web.code_line(code), f"Access code: {code}")

    def test_network_mode_needs_a_strong_code(self) -> None:
        with mock.patch.dict(os.environ, {"SG_LOCAL_BRIDGE_CODE": "short"}):
            code, _, err = self.run_cli("web", "--host", "0.0.0.0")
        self.assertEqual(code, 1)
        self.assertIn("too short", err)

    def test_cloud_starts_the_daemon_on_all_interfaces(self) -> None:
        with mock.patch.dict(os.environ, {"PORT": "9123", "SG_LOCAL_BRIDGE_CODE": ""}), \
                mock.patch.object(cli.os, "execve") as execve:
            code, out, _ = self.run_cli("cloud")
        self.assertEqual(code, 0)
        program, argv, env = execve.call_args.args
        self.assertEqual(argv[1:], ["-m", "sg_local.daemon"])
        self.assertEqual((env["SG_LOCAL_DAEMON_WEB_HOST"], env["SG_LOCAL_WEB_PORT"]), ("0.0.0.0", "9123"))
        self.assertEqual(env["SG_LOCAL_LOG_STDOUT"], "1")
        # A code is created on first run but never printed.
        code_value = cli.web.load_code(create=False)
        self.assertTrue(code_value)
        self.assertNotIn(code_value, out)
        self.assertIn("--show-code", out)

    def test_cloud_port_order(self) -> None:
        cases = [
            ({"PORT": "9123", "SG_LOCAL_WEB_PORT": "9000"}, [], "9123"),
            ({"PORT": "", "SG_LOCAL_WEB_PORT": "9000"}, [], "9000"),
            ({"PORT": "9123"}, ["--port", "9555"], "9555"),
        ]
        for env, extra, expected in cases:
            with mock.patch.dict(os.environ, env), mock.patch.object(cli.os, "execve") as execve:
                self.assertEqual(self.run_cli("cloud", *extra)[0], 0)
            self.assertEqual(execve.call_args.args[2]["SG_LOCAL_WEB_PORT"], expected)

    def test_cloud_refuses_a_short_custom_code(self) -> None:
        with mock.patch.dict(os.environ, {"SG_LOCAL_BRIDGE_CODE": "abc123"}), \
                mock.patch.object(cli.os, "execve") as execve:
            code, _, err = self.run_cli("cloud")
        self.assertEqual(code, 1)
        self.assertIn("too short", err)
        execve.assert_not_called()

    @unittest.skipUnless(Path("/proc/self/cmdline").exists(), "the no-ps path reads /proc (Linux)")
    def test_daemon_is_recognised_without_ps(self) -> None:
        from sg_local import state

        with mock.patch.object(state.subprocess, "run", side_effect=OSError("no ps")):
            self.assertIn("python", state._command_line(os.getpid()).lower())


class FakeSession:
    started: list[str] = []

    def __init__(self, workspace: dict, logger: object = None) -> None:
        self.name = workspace["name"]
        self.invalid_token = False
        self.last_error = None
        FakeSession.started.append(workspace["user_id"])

    async def run(self) -> None:
        # Runs until stop(), like the real session (otherwise stopping waits
        # out the daemon's 8 s timeout). stop() can come before run() starts.
        self._stopped = asyncio.Event()
        if getattr(self, "_stop_requested", False):
            return
        await self._stopped.wait()

    async def stop(self) -> None:
        self._stop_requested = True
        stopped = getattr(self, "_stopped", None)
        if stopped is not None:
            stopped.set()

    def snapshot(self) -> dict:
        return {"status": "active"}


class ReconcileTests(TempConfig):
    def test_duplicate_team_ids_do_not_flap(self) -> None:
        cfg = {**config.default_config(), "workspaces": [workspace("T1", "U1"), workspace("T1", "U2")]}
        config.save_config(cfg)
        FakeSession.started = []

        async def run() -> None:
            supervisor = daemon.Daemon()
            supervisor.load_config(initial=True)
            for _ in range(5):
                await supervisor.reconcile()
            await supervisor.stop_all()

        with mock.patch.object(daemon, "PresenceSession", FakeSession):
            asyncio.run(run())
        self.assertEqual(FakeSession.started, ["U1"])


if __name__ == "__main__":
    unittest.main()


class PidAliveTests(unittest.TestCase):
    def test_exited_but_uncollected_process_is_not_alive(self) -> None:
        import subprocess
        import sys
        import time

        from sg_local import state

        child = subprocess.Popen([sys.executable, "-c", "pass"])
        try:
            # Wait for it to exit without collecting it, so it stays a zombie.
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and not state._is_zombie(child.pid):
                time.sleep(0.05)
            self.assertTrue(state._is_zombie(child.pid))
            self.assertFalse(state.pid_alive(child.pid))
        finally:
            child.wait(timeout=10)
        self.assertTrue(state.pid_alive(os.getpid()))

    def test_zombie_check_uses_ps_without_proc(self) -> None:
        from sg_local import state

        real_read = Path.read_text

        def no_proc(path: Path, *args, **kwargs):
            if str(path).startswith("/proc/"):
                raise OSError("no /proc")
            return real_read(path, *args, **kwargs)

        answer = mock.Mock(stdout="Z+\n")
        with mock.patch.object(Path, "read_text", no_proc), \
                mock.patch.object(state.subprocess, "run", return_value=answer) as run:
            self.assertTrue(state._is_zombie(12345))
        self.assertEqual(run.call_args.args[0], ["ps", "-p", "12345", "-o", "stat="])
        answer.stdout = "S\n"
        with mock.patch.object(Path, "read_text", no_proc), \
                mock.patch.object(state.subprocess, "run", return_value=answer):
            self.assertFalse(state._is_zombie(12345))


class PortHolderTests(unittest.TestCase):
    """`sg-local web` must not call an older Stillgreen on the port its own."""

    def test_older_holder_is_named_with_how_to_stop_it(self) -> None:
        with mock.patch.object(cli, "_health", return_value={"app": "stillgreen", "pid": 77094, "build": "old"}), \
                mock.patch.object(cli.state, "daemon_pid", return_value=4242):
            problem = cli._port_holder_problem(8765)
        self.assertIn("pid 77094", problem)
        self.assertIn("kill 77094", problem)
        self.assertIn("pid 4242", problem)

    def test_holder_too_old_to_say_its_pid(self) -> None:
        with mock.patch.object(cli, "_health", return_value={"app": "stillgreen"}), \
                mock.patch.object(cli.state, "daemon_pid", return_value=None):
            problem = cli._port_holder_problem(8765)
        self.assertIn("lsof -nP -iTCP:8765", problem)

    def test_this_copy_or_nobody_is_fine(self) -> None:
        with mock.patch.object(cli, "_health", return_value={"app": "stillgreen", "pid": 1, "build": cli.state.build_id()}):
            self.assertIsNone(cli._port_holder_problem(8765))
        with mock.patch.object(cli, "_health", return_value=None):
            self.assertIsNone(cli._port_holder_problem(8765))


class OutdatedDaemonTests(unittest.TestCase):
    """`sg-local web` must not reuse a daemon running other program files:
    its page then failed to load (a blank control page)."""

    def run_check(self, *, pending: bool, launchd_loaded: bool = False) -> tuple[bool, mock.Mock, str]:
        runtime = {"pid": 42, "build": "old"}
        restart = mock.Mock(return_value=0)
        out = io.StringIO()
        with mock.patch.object(cli.state, "daemon_pid", return_value=42), mock.patch.object(
            cli.state, "read_state", return_value=runtime
        ), mock.patch.object(cli.state, "update_pending", return_value=pending), mock.patch.object(
            cli, "cmd_restart", restart
        ), mock.patch.object(cli, "_control_page_up", return_value=True), mock.patch.object(
            cli.launchd, "loaded", return_value=launchd_loaded
        ), redirect_stdout(out):
            ok = cli._restart_if_outdated(mock.Mock(), 8765)
        return ok, restart, out.getvalue()

    def test_outdated_daemon_is_restarted_with_a_plain_message(self) -> None:
        ok, restart, text = self.run_check(pending=True)
        self.assertTrue(ok)
        restart.assert_called_once()
        self.assertIn("older copy", text)

    def test_current_daemon_is_left_alone(self) -> None:
        ok, restart, text = self.run_check(pending=False)
        self.assertTrue(ok)
        restart.assert_not_called()
        self.assertEqual(text, "")

    def test_login_item_from_another_folder_is_explained(self) -> None:
        _, _, text = self.run_check(pending=True, launchd_loaded=True)
        self.assertIn("./sg-local install-launchd", text)


class HomeScreenTests(TempConfig):
    """A bare `sg-local` shows a home screen whose next step follows the setup."""

    def test_next_step_follows_setup(self) -> None:
        with mock.patch.object(cli.state, "daemon_pid", return_value=None):
            code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("not running", out)
        self.assertIn("sg-local web --daemon --open", out)

        with mock.patch.object(cli.state, "daemon_pid", return_value=123):
            _, out, _ = self.run_cli()
            self.assertIn("Add your Slack", out)
            cfg = config.load_config()
            cfg["workspaces"] = [workspace()]
            config.save_config(cfg)
            _, out, _ = self.run_cli()
        self.assertIn("1 workspace", out)
        self.assertIn("All set", out)
        self.assertNotIn("\033[", out)


class FullScreenTests(unittest.TestCase):
    def test_every_key_runs_a_real_command(self) -> None:
        from sg_local import tui

        parser = cli.build_parser()
        for key, _, command in tui.KEYS:
            if command:
                with self.subTest(key=key):
                    parser.parse_args(command)

    def test_pipes_get_plain_text(self) -> None:
        from sg_local import tui

        with mock.patch.dict(os.environ, {"SG_LOCAL_NO_TUI": "1"}):
            self.assertFalse(tui.wanted())
