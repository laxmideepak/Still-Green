"""Tests for the local/cloud control surface."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from sg_local import config, state, web


class WebTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.config_dir = root / "config"
        self.state_dir = root / "state"
        self.patches = [
            mock.patch.multiple(
                config,
                CONFIG_DIR=self.config_dir,
                STATE_DIR=self.state_dir,
                CONFIG_PATH=self.config_dir / "config.json",
                STATE_PATH=self.state_dir / "state.json",
                PID_PATH=self.state_dir / "daemon.pid",
                LOCK_PATH=self.state_dir / "daemon.lock",
                LOG_PATH=self.state_dir / "daemon.log",
                PAUSE_PATH=self.state_dir / "pause.json",
                STAY_PATH=self.state_dir / "stay.json",
            ),
            mock.patch.object(web, "BRIDGE_PATH", self.config_dir / "bridge.json"),
            mock.patch.dict(os.environ, {"SG_LOCAL_BRIDGE_CODE": ""}, clear=False),
        ]
        for patch in self.patches:
            patch.start()
        config.ensure_dirs()
        throttle = mock.patch.object(web, "THROTTLE", web.FailureThrottle())
        throttle.start()
        self.patches.append(throttle)
        self.code = web.load_code()
        self.server = web.make_server("127.0.0.1", 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        for patch in reversed(self.patches):
            patch.stop()
        self.temp.cleanup()

    def request(
        self,
        path: str,
        *,
        method: str = "GET",
        body: dict | None = None,
        code: str | None = None,
        origin: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> tuple[int, dict | str, dict[str, str]]:
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Content-Type": "application/json", **(extra_headers or {})}
        if code is not None:
            headers["Authorization"] = f"Bearer {code}"
        if origin:
            headers["Origin"] = origin
        request = urllib.request.Request(
            self.base + path, data=data, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                raw = response.read().decode()
                return response.status, self._decode(raw), dict(response.headers)
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode()
            return exc.code, self._decode(raw), dict(exc.headers)

    @staticmethod
    def _decode(raw: str) -> dict | str:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw

    def write_config(self, workspaces: list[dict] | None = None) -> None:
        cfg = config.default_config()
        cfg["workspaces"] = workspaces or []
        config.save_config(cfg)


class AuthTests(WebTestCase):
    def test_health_is_public(self) -> None:
        status, body, _ = self.request("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertEqual(body["app"], "stillgreen")

    def test_state_requires_code(self) -> None:
        status, body, _ = self.request("/api/state")
        self.assertEqual(status, 401)
        self.assertFalse(body["ok"])

    def test_state_accepts_code(self) -> None:
        self.write_config()
        status, body, _ = self.request("/api/state", code=self.code)
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertEqual(body["workspaces"], [])

    def test_bad_code_is_rejected(self) -> None:
        status, _, _ = self.request("/api/state", code="SG-WRONG-WRONG-WRONG")
        self.assertEqual(status, 401)

    def test_cors_allows_localhost(self) -> None:
        status, _, headers = self.request("/api/health", origin="http://localhost:3010")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "http://localhost:3010")
        self.assertEqual(headers.get("Access-Control-Allow-Private-Network"), "true")
        self.assertNotIn("Access-Control-Allow-Credentials", headers)

        # Anyone can deploy to vercel.app, so other subdomains are not trusted.
        status, _, headers = self.request("/api/health", origin="https://evil.vercel.app")
        self.assertNotIn("Access-Control-Allow-Origin", headers)

        status, _, headers = self.request("/api/health", origin="http://localhost:3000")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "http://localhost:3000")

    def test_cors_rejects_unknown_origin(self) -> None:
        status, _, headers = self.request("/api/health", origin="https://example.com")
        self.assertEqual(status, 200)
        self.assertNotIn("Access-Control-Allow-Origin", headers)

    def test_unknown_origin_cannot_mutate_even_with_code(self) -> None:
        status, body, _ = self.request(
            "/api/pause",
            method="POST",
            body={"duration": "1h"},
            code=self.code,
            origin="https://example.com",
        )
        self.assertEqual(status, 403)
        self.assertIn("origin", body["error"])


class StateTests(WebTestCase):
    def test_state_never_contains_tokens(self) -> None:
        self.write_config(
            [
                {
                    "name": "Fieldwork",
                    "team_id": "T123",
                    "user_id": "U123",
                    "xoxc": "xoxc-secret-value",
                    "xoxd": "xoxd-secret-value",
                }
            ]
        )
        status, body, _ = self.request("/api/state", code=self.code)
        self.assertEqual(status, 200)
        rendered = json.dumps(body)
        self.assertNotIn("xoxc-secret-value", rendered)
        self.assertNotIn("xoxd-secret-value", rendered)
        self.assertEqual(body["workspaces"][0]["name"], "Fieldwork")
        self.assertEqual(body["workspaces"][0]["status"], "daemon_stopped")

    def test_schedule_update(self) -> None:
        status, body, _ = self.request(
            "/api/schedule",
            method="POST",
            code=self.code,
            body={
                "mode": "scheduled",
                "active_days": ["monday", "tuesday"],
                "start_time": "08:30",
                "end_time": "16:45",
                "timezone": "UTC",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["schedule"]["mode"], "scheduled")
        self.assertEqual(body["schedule"]["start_time"], "08:30")
        saved = config.load_config()
        self.assertEqual(saved["schedule"]["active_days"], ["monday", "tuesday"])

    def test_schedule_rejects_bad_timezone(self) -> None:
        status, body, _ = self.request(
            "/api/schedule",
            method="POST",
            code=self.code,
            body={"mode": "scheduled", "timezone": "Mars/Olympus"},
        )
        self.assertEqual(status, 400)
        self.assertIn("timezone", body["error"])

    def test_pause_and_resume(self) -> None:
        status, body, _ = self.request(
            "/api/pause", method="POST", code=self.code, body={"duration": "1h"}
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["paused"])
        self.assertIsNotNone(config.read_pause())

        status, body, _ = self.request(
            "/api/resume", method="POST", code=self.code, body={}
        )
        self.assertEqual(status, 200)
        self.assertFalse(body["paused"])
        self.assertIsNone(config.read_pause())

    def test_global_resume_keeps_a_workspace_paused_on_its_own(self) -> None:
        cfg = config.default_config()
        cfg["workspaces"] = [{"team_id": "T1", "user_id": "U1", "name": "Acme", "xoxc": "xoxc-1", "xoxd": "xoxd-1", "paused": True}]
        config.save_config(cfg)
        config.write_pause(None)
        status, _, _ = self.request("/api/resume", method="POST", code=self.code, body={})
        self.assertEqual(status, 200)
        self.assertIsNone(config.read_pause())
        self.assertTrue(config.load_config()["workspaces"][0]["paused"])

    def test_stay_override(self) -> None:
        status, body, _ = self.request(
            "/api/stay", method="POST", code=self.code, body={"duration": "30m"}
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["stay_active"])
        until = datetime.fromisoformat(body["stay_until"])
        self.assertGreater(until, datetime.now(timezone.utc))

        status, body, _ = self.request(
            "/api/stay", method="POST", code=self.code, body={"cancel": True}
        )
        self.assertEqual(status, 200)
        self.assertFalse(body["stay_active"])

    def test_add_workspace_verifies_and_stores_tokens(self) -> None:
        with mock.patch.object(web, "SlackClient") as client:
            client.return_value.auth_test.return_value = {
                "ok": True,
                "team_id": "T999",
                "user_id": "U999",
                "team": "Acme",
            }
            status, body, _ = self.request(
                "/api/workspaces",
                method="POST",
                code=self.code,
                body={"xoxc": "xoxc-abc", "xoxd": "xoxd-def"},
            )
        self.assertEqual(status, 200)
        self.assertEqual(body["name"], "Acme")
        saved = config.load_config()["workspaces"][0]
        self.assertEqual(saved["xoxc"], "xoxc-abc")
        self.assertEqual(saved["xoxd"], "xoxd-def")
        self.assertNotIn("xoxc", json.dumps(body))

    def test_add_workspace_rejects_bad_prefix(self) -> None:
        status, body, _ = self.request(
            "/api/workspaces",
            method="POST",
            code=self.code,
            body={"xoxc": "nope", "xoxd": "xoxd-def"},
        )
        self.assertEqual(status, 400)
        self.assertIn("xoxc", body["error"])

    def test_remove_workspace(self) -> None:
        self.write_config(
            [
                {
                    "name": "Fieldwork",
                    "team_id": "T123",
                    "user_id": "U123",
                    "xoxc": "xoxc-abc",
                    "xoxd": "xoxd-def",
                }
            ]
        )
        status, body, _ = self.request(
            "/api/workspaces/T123", method="DELETE", code=self.code
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["removed"], "Fieldwork")
        self.assertEqual(config.load_config()["workspaces"], [])


class PageTests(unittest.TestCase):
    def test_page_embeds_code_only_when_requested(self) -> None:
        embedded = web.render_page("SG-TEST-CODE", True)
        self.assertIn("SG-TEST-CODE", embedded)
        bare = web.render_page("", False)
        self.assertNotIn("SG-TEST-CODE", bare)
        self.assertIn("Enter the access code", bare)

    def test_page_has_no_inline_scripts(self) -> None:
        page = web.render_page("", False)
        self.assertNotIn("<script>", page)
        self.assertIn('src="/app.js"', page)

    def test_code_shape(self) -> None:
        code = web.generate_code()
        self.assertRegex(code, r"^SG-[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$")

    def test_origin_rules(self) -> None:
        with mock.patch.dict(os.environ, {"SG_LOCAL_WEB_ORIGIN": "https://stillgreen.app"}):
            self.assertTrue(web.origin_allowed("https://stillgreen.app"))
            self.assertTrue(web.origin_allowed("http://localhost:3010"))
            self.assertFalse(web.origin_allowed("https://stillgreen.vercel.app"))
            self.assertFalse(web.origin_allowed("https://demo.vercel.app"))
            self.assertFalse(web.origin_allowed("https://evil.example"))

    def test_extension_origins(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SG_LOCAL_ALLOW_EXTENSIONS", None)
            self.assertTrue(
                web.origin_allowed("chrome-extension://abcdefghijklmnopabcdefghijklmnop")
            )
            self.assertFalse(web.origin_allowed("https://evil.example"))

        with mock.patch.dict(os.environ, {"SG_LOCAL_ALLOW_EXTENSIONS": "0"}):
            self.assertFalse(
                web.origin_allowed("chrome-extension://abcdefghijklmnopabcdefghijklmnop")
            )


class StaticTests(WebTestCase):
    def test_stylesheets_are_served(self) -> None:
        for name in ("tokens.css", "ui.css", "app.css"):
            status, body, headers = self.request(f"/{name}")
            self.assertEqual(status, 200, name)
            self.assertTrue(headers["Content-Type"].startswith("text/css"), name)
            self.assertIsInstance(body, str)
            self.assertTrue(body.strip(), name)


class SecurityTests(WebTestCase):
    """Regression tests for the control server's security checks."""

    def test_page_code_is_not_readable_cross_origin(self) -> None:
        key = web.open_key()
        for origin in ("https://evil.vercel.app", "http://localhost:3000", "chrome-extension://x"):
            status, page, headers = self.request(f"/?k={key}", origin=origin)
            self.assertEqual(status, 200)
            self.assertNotIn("Access-Control-Allow-Origin", headers)
            self.assertIn(self.code, page)  # visible only to a same-origin visit

    def test_code_is_embedded_only_with_the_open_key(self) -> None:
        # Another account on this computer can reach 127.0.0.1 but cannot
        # read the 0600 open-key file, so it gets the locked page.
        for path in ("/", "/?k=", "/?k=wrong"):
            status, page, _ = self.request(path)
            self.assertEqual(status, 200)
            self.assertNotIn(self.code, page, path)
        status, page, _ = self.request(f"/?k={web.open_key()}")
        self.assertIn(self.code, page)
        mode = (self.config_dir / "open-key").stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_request_log_leaves_out_the_open_key_and_good_answers(self) -> None:
        import contextlib
        import io

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.request(f"/?k={web.open_key()}")  # 200: not written
            self.request(f"/api/state?k={web.open_key()}")  # 401: written, no query
        logged = out.getvalue()
        self.assertNotIn(web.open_key(), logged)
        self.assertNotIn(" 200 ", logged)
        self.assertIn("/api/state", logged)
        self.assertIn(" 401 ", logged)

    def test_daemon_request_lines_use_its_log_and_stay_out_of_activity(self) -> None:
        with mock.patch.object(web, "LOG_TO_DAEMON", True), self.assertLogs("sg_local.web", "INFO") as logs:
            self.request("/api/state")  # 401: written
        self.assertIn("[web] ", logs.records[0].getMessage())
        config.LOG_PATH.write_text(
            '2026-01-01 10:00:00 INFO [web] "GET /api/state HTTP/1.1" 401 -\n'
            "2026-01-01 10:00:01 INFO [Acme] presence verified active\n",
            encoding="utf-8",
        )
        self.assertEqual([event["workspace"] for event in web._activity(web._log_entries(500))], ["Acme"])

    def test_health_names_the_process_and_build(self) -> None:
        status, body, _ = self.request("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["pid"], os.getpid())
        self.assertEqual(body["build"], web.state.build_id())

    def test_foreign_host_is_refused(self) -> None:
        # A DNS-rebinding page reaches 127.0.0.1 under its own host name.
        port = self.server.server_address[1]
        host = {"Host": f"rebind.attacker.example:{port}"}
        status, page, _ = self.request("/", extra_headers=host)
        self.assertEqual(status, 421)
        self.assertNotIn(self.code, str(page))
        status, _, _ = self.request("/api/state", code=self.code, extra_headers=host)
        self.assertEqual(status, 421)
        status, _, _ = self.request("/api/state", code=self.code, extra_headers={"Host": f"localhost:{port}"})
        self.assertEqual(status, 200)

    def test_code_is_not_embedded_behind_a_proxy(self) -> None:
        status, page, _ = self.request("/", extra_headers={"X-Forwarded-For": "203.0.113.9"})
        self.assertEqual(status, 200)
        self.assertNotIn(self.code, page)

    def test_extra_hosts_can_be_allowed(self) -> None:
        with mock.patch.dict(os.environ, {"SG_LOCAL_WEB_HOSTS": "box.lan"}):
            self.assertTrue(web.host_allowed("box.lan:8765", "127.0.0.1"))
            self.assertFalse(web.host_allowed("other.lan", "127.0.0.1"))
        self.assertTrue(web.host_allowed("[::1]:8765", "127.0.0.1"))
        self.assertFalse(web.host_allowed("", "127.0.0.1"))

    def test_non_ascii_code_is_a_clean_401(self) -> None:
        status, _, _ = self.request("/api/state", code="SG-\u00e9\u00e9")
        self.assertEqual(status, 401)

    def test_unicode_dashes_in_code_are_accepted(self) -> None:
        pasted = self.code.replace("-", "\u2013")
        request = urllib.request.Request(
            self.base + "/api/state",
            headers={"Authorization": ("Bearer " + pasted).encode("utf-8").decode("latin-1")},
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            self.assertEqual(response.status, 200)

    def test_code_comparison_ignores_case_and_spaces(self) -> None:
        # Clients upper-case the code; a lowercase custom code must still work.
        with mock.patch.dict(os.environ, {"SG_LOCAL_BRIDGE_CODE": "3f9a0c1e7b2d4a6f8e1c"}):
            for sent in ("3f9a0c1e7b2d4a6f8e1c", "3F9A0C1E7B2D4A6F8E1C", "3f9a 0c1e 7b2d 4a6f 8e1c"):
                status, _, _ = self.request("/api/state", code=sent)
                self.assertEqual(status, 200, sent)
            status, _, _ = self.request("/api/state", code="3f9a0c1e7b2d4a6f8e1d")
            self.assertEqual(status, 401)

    def test_unknown_origin_gets_a_readable_refusal_without_data(self) -> None:
        status, body, headers = self.request("/api/state", code=self.code, origin="https://evil.example")
        self.assertEqual(status, 403)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "https://evil.example")
        self.assertEqual(set(body), {"ok", "error", "error_code", "error_info"})
        self.assertEqual(body["error_code"], "origin_not_allowed")
        self.assertIn("SG_LOCAL_WEB_ORIGIN", body["error"])

    def test_wrong_codes_are_rate_limited(self) -> None:
        for _ in range(10):
            status, _, _ = self.request("/api/state", code="SG-WRNG-WRNG-WRNG")
            self.assertEqual(status, 401)
        status, body, _ = self.request("/api/state", code="SG-WRNG-WRNG-WRNG")
        self.assertEqual(status, 429)
        self.assertIn("too many", body["error"])
        # While locked out, even the right code waits, so guessing gains nothing.
        status, _, _ = self.request("/api/state", code=self.code)
        self.assertEqual(status, 429)
        # The limit lifts once the window passes.
        web.THROTTLE.window = 0.0
        status, _, _ = self.request("/api/state", code=self.code)
        self.assertEqual(status, 200)

    def test_shell_port_does_not_move_the_local_page(self) -> None:
        # PORT=3000 is common in a developer's shell; only `sg-local cloud` reads it.
        with mock.patch.dict(os.environ, {"SG_LOCAL_WEB_PORT": "", "PORT": "3000"}):
            self.assertEqual(web.port_from_env(), web.DEFAULT_PORT)

    def test_one_visitor_cannot_lock_out_another_behind_a_proxy(self) -> None:
        with mock.patch.dict(os.environ, {"SG_LOCAL_TRUSTED_PROXY": "caddy"}):
            for _ in range(12):
                self.request("/api/state", code="SG-WRNG-WRNG-WRNG",
                             extra_headers={"X-Forwarded-For": "203.0.113.7"})
            status, _, _ = self.request("/api/state", code="SG-WRNG-WRNG-WRNG",
                                        extra_headers={"X-Forwarded-For": "203.0.113.7"})
            self.assertEqual(status, 429)
            status, _, _ = self.request("/api/state", code=self.code,
                                        extra_headers={"X-Forwarded-For": "198.51.100.4"})
            self.assertEqual(status, 200)

    def test_forwarding_headers_are_only_trusted_from_the_named_proxy(self) -> None:
        headers = {"X-Forwarded-For": "1.1.1.1, 203.0.113.7", "Fly-Client-IP": "9.9.9.9"}
        with mock.patch.dict(os.environ, {"SG_LOCAL_TRUSTED_PROXY": ""}):
            self.assertEqual(web.client_key("172.18.0.2", headers), "172.18.0.2")
        with mock.patch.dict(os.environ, {"SG_LOCAL_TRUSTED_PROXY": "caddy"}):
            self.assertEqual(web.client_key("172.18.0.2", headers), "203.0.113.7")
        with mock.patch.dict(os.environ, {"SG_LOCAL_TRUSTED_PROXY": "fly"}):
            self.assertEqual(web.client_key("172.18.0.2", headers), "9.9.9.9")
        self.assertEqual(web.client_key("2001:db8::1", {}), "2001:db8::/64")

    def test_throttle_memory_stays_bounded(self) -> None:
        throttle = web.FailureThrottle(limit=10, window=60.0, max_keys=100)
        for i in range(1000):
            throttle.fail(f"10.0.{i // 250}.{i % 250}")
        self.assertLessEqual(len(throttle._failures), 100)
        self.assertFalse(throttle.blocked("never-failed"))
        self.assertNotIn("never-failed", throttle._failures)

    def test_rotate_is_refused_from_another_origin(self) -> None:
        status, _, _ = self.request(
            "/api/code/rotate", method="POST", code=self.code, body={},
            origin="chrome-extension://abcdefghijklmnopabcdefghijklmnop",
        )
        self.assertEqual(status, 403)
        self.assertEqual(web.load_code(create=False), self.code)


class DataSafetyTests(WebTestCase):
    def test_corrupt_config_is_never_overwritten(self) -> None:
        config.CONFIG_PATH.write_text('{"workspaces": [{"team_id": "T1"', encoding="utf-8")
        before = config.CONFIG_PATH.read_text(encoding="utf-8")
        for path, body in (
            ("/api/schedule", {"mode": "always"}),
            ("/api/pause", {"workspace": "T1"}),
        ):
            status, payload, _ = self.request(path, method="POST", code=self.code, body=body)
            self.assertEqual(status, 400, payload)
            self.assertIn("Cannot read", payload["error"])
        self.assertEqual(config.CONFIG_PATH.read_text(encoding="utf-8"), before)
        status, state_body, _ = self.request("/api/state", code=self.code)
        self.assertEqual(status, 200)
        self.assertIn("Cannot read", state_body["config_error"])

    def test_concurrent_adds_keep_every_workspace(self) -> None:
        import time as _time

        def slow_auth(xoxc: str, xoxd: str) -> dict:
            _time.sleep(0.2)
            team = xoxc.split("-")[-1]
            return {"ok": True, "team_id": team, "user_id": "U" + team, "team": team}

        with mock.patch.object(web, "verify_tokens", side_effect=slow_auth):
            threads = [
                threading.Thread(
                    target=self.request,
                    args=("/api/workspaces",),
                    kwargs={"method": "POST", "code": self.code,
                            "body": {"xoxc": f"xoxc-T{i}", "xoxd": "xoxd-x"}},
                )
                for i in range(5)
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        teams = sorted(w["team_id"] for w in config.load_config()["workspaces"])
        self.assertEqual(teams, [f"T{i}" for i in range(5)])

    def test_mutation_response_shows_the_new_pause_and_stay(self) -> None:
        # Even when the daemon's state file still says otherwise.
        state.write_state({"pid": 1, "paused": False, "stay_active": False, "workspaces": []})
        with mock.patch.object(state, "daemon_pid", return_value=1):
            _, body, _ = self.request("/api/pause", method="POST", code=self.code, body={"duration": "1h"})
            self.assertTrue(body["paused"])
            _, body, _ = self.request("/api/stay", method="POST", code=self.code, body={"duration": "30m"})
            self.assertTrue(body["stay_active"])
            _, body, _ = self.request("/api/resume", method="POST", code=self.code, body={})
            self.assertFalse(body["paused"])

    def test_stay_until_a_time(self) -> None:
        from datetime import timedelta as _td

        later = (datetime.now(timezone.utc) + _td(hours=2)).astimezone()
        status, body, _ = self.request("/api/stay", method="POST", code=self.code,
                                       body={"until": later.isoformat(timespec="seconds")})
        self.assertEqual(status, 200, body)
        self.assertTrue(body["stay_active"])
        saved = datetime.fromisoformat(body["stay_until"])
        self.assertLess(abs((saved - later).total_seconds()), 2)
        for bad in ("2020-01-01T09:00:00+00:00", "2026-13-01T09:00", "tomorrow", "2030-01-01T09:00:00"):
            status, payload, _ = self.request("/api/stay", method="POST", code=self.code, body={"until": bad})
            self.assertEqual(status, 400, (bad, payload))

    def test_bad_inputs_are_400_not_500(self) -> None:
        for path, body in (
            ("/api/schedule", {"mode": "scheduled", "active_days": []}),
            ("/api/schedule", {"mode": "scheduled", "active_days": 123}),
            ("/api/schedule", {"mode": "scheduled", "start_time": 900}),
            ("/api/schedule", {"mode": "scheduled", "start_time": "09:00", "end_time": "09:00"}),
            ("/api/pause", {"duration": "99999999999w"}),
            ("/api/stay", {"duration": "400d"}),
        ):
            status, payload, _ = self.request(path, method="POST", code=self.code, body=body)
            self.assertEqual(status, 400, (path, body, payload))

    def test_delete_only_removes_by_exact_route(self) -> None:
        self.write_config([{"name": "A", "team_id": "T1", "user_id": "U1",
                            "xoxc": "xoxc-a", "xoxd": "xoxd-a"}])
        status, _, _ = self.request("/api/workspaces/T1/:pause", method="DELETE", code=self.code)
        self.assertEqual(status, 404)
        self.assertEqual(len(config.load_config()["workspaces"]), 1)

    def test_daemon_level_log_lines_reach_the_activity_feed(self) -> None:
        config.LOG_PATH.write_text(
            "2026-10-30 10:00:00 ERROR tokens for Acme were rejected; update them\n"
            "2026-10-30 10:00:01 INFO mode: paused until resumed\n"
            "2026-10-30 10:00:02 INFO [Acme] connected to Slack WebSocket (initial)\n",
            encoding="utf-8",
        )
        events = web._activity(web._log_entries(500))
        self.assertEqual([e["tone"] for e in events], ["green", "muted", "amber"])
        self.assertEqual(events[2]["workspace"], "")

    def test_activity_entries_carry_plain_words_and_a_zoned_time(self) -> None:
        config.LOG_PATH.write_text(
            "2026-10-30 10:00:00 INFO daemon started (pid 22492)\n"
            "2026-10-30 10:00:01 INFO config loaded: 1 workspace(s), schedule: always on\n"
            "2026-10-30 10:00:02 INFO mode: stay online until 2026-10-30T12:00:00+00:00\n"
            "2026-10-30 10:00:03 INFO [Acme] connected to Slack WebSocket (initial)\n",
            encoding="utf-8",
        )
        events = web._activity(web._log_entries(500))
        self.assertEqual(
            [e["summary"] for e in events],
            ["Connected to Slack", "Keep me online started", "Settings loaded: 1 workspace", "Stillgreen started"],
        )
        # The raw line is still there, and no summary leaks a pid or ISO time.
        self.assertIn("pid", events[3]["text"])
        for event in events:
            self.assertNotRegex(event["summary"], r"pid|\d{4}-\d{2}-\d{2}T")
            self.assertRegex(event["at"], r"^2026-10-30T10:00:0\d[+-]\d{2}:\d{2}$")

    def test_state_carries_the_grouped_feed_and_today(self) -> None:
        config.LOG_PATH.write_text(
            "2026-10-30 10:00:00 INFO [Acme] presence is away; reconnecting to reset it\n"
            "2026-10-30 10:00:01 INFO [Acme] received hello from Slack\n"
            "2026-10-30 10:00:30 INFO [Acme] presence is active\n",
            encoding="utf-8",
        )
        view = web._activity_view(["Acme"])
        self.assertEqual(len(view["activity"]), 3)
        self.assertEqual([item["kind"] for item in view["activity_feed"]], ["reconnect"])
        self.assertEqual(view["activity_feed"][0]["summary"], "Away for 30 s, then fixed")
        self.assertIn("activity_today", web.build_state())


if __name__ == "__main__":
    unittest.main()
