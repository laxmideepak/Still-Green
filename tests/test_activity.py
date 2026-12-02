"""The grouped activity feed and today's timeline (sg_local/activity.py)."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from sg_local import activity

ZONE = timezone(timedelta(hours=-5))


def entry(clock: str, text: str, workspace: str = "Acme", day: str = "2026-12-02") -> dict:
    at = datetime.strptime(f"{day} {clock}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZONE)
    return {
        "date": day,
        "time": clock[:5],
        "at": at.isoformat(),
        "workspace": workspace,
        "text": text,
        "summary": text,
        "tone": "muted",
        "level": "INFO",
        "dt": at,
    }


AWAY_AND_BACK = [
    entry("14:01:12", "presence is away; reconnecting to reset it"),
    entry("14:01:12", "reconnecting to reset presence (away)"),
    entry("14:01:14", "connected to Slack WebSocket (reconnect)"),
    entry("14:01:15", "received hello from Slack"),
    entry("14:01:53", "presence is active"),
]


class FeedTest(unittest.TestCase):
    def test_an_away_and_its_fix_become_one_item(self) -> None:
        feed = activity.build_feed(AWAY_AND_BACK)
        self.assertEqual(len(feed), 1)
        item = feed[0]
        self.assertEqual(item["kind"], "reconnect")
        self.assertEqual(item["summary"], "Away for 41 s, then fixed")
        self.assertEqual(item["seconds"], 41)
        self.assertFalse(item["ongoing"])
        self.assertEqual(len(item["steps"]), 5)
        self.assertNotIn("dt", item["steps"][0])

    def test_a_dropped_connection_ends_when_slack_says_hello(self) -> None:
        feed = activity.build_feed([
            entry("10:47:00", "WebSocket closed (code 1006); will reconnect"),
            entry("10:47:11", "connected to Slack WebSocket (reconnect)"),
            entry("10:47:12", "received hello from Slack"),
            entry("11:00:00", "mode: stay online until later", workspace=""),
        ])
        self.assertEqual([item["kind"] for item in feed], ["event", "reconnect"])
        self.assertEqual(feed[1]["summary"], "Connection dropped for 12 s")

    def test_an_unfinished_reconnect_is_shown_as_ongoing(self) -> None:
        feed = activity.build_feed(AWAY_AND_BACK[:3])
        self.assertTrue(feed[0]["ongoing"])
        self.assertEqual(feed[0]["tone"], "amber")
        self.assertEqual(feed[0]["summary"], "Reconnecting to Slack")

    def test_a_restart_closes_an_open_reconnect(self) -> None:
        feed = activity.build_feed(AWAY_AND_BACK[:2] + [entry("15:00:00", "daemon started (pid 1)", workspace="")])
        self.assertEqual(feed[1]["kind"], "reconnect")
        self.assertFalse(feed[1]["ongoing"])
        self.assertEqual(feed[1]["summary"], "Slack showed you as away")
        self.assertEqual(feed[0]["kind"], "event")

    def test_workspaces_are_grouped_separately(self) -> None:
        other = [{**item, "workspace": "Other"} for item in AWAY_AND_BACK]
        feed = activity.build_feed(AWAY_AND_BACK + other)
        self.assertEqual([item["workspace"] for item in feed], ["Other", "Acme"])

    def test_a_sign_out_is_red(self) -> None:
        feed = activity.build_feed([entry("09:00:00", "tokens for Acme were rejected; update them", workspace="")])
        self.assertEqual(feed[0]["tone"], "red")


class TodayTest(unittest.TestCase):
    def test_counts_gaps_and_active_time_for_today(self) -> None:
        entries = [entry("15:01:00", "presence is active", day="2026-12-01")] + AWAY_AND_BACK
        now = datetime(2026, 12, 2, 16, 0, tzinfo=ZONE)
        today = activity.build_today(entries, ["Acme"], now)
        assert today is not None
        self.assertEqual(today["start"], "2026-12-02T00:00:00-05:00")
        self.assertEqual(today["gaps"], 1)
        self.assertEqual(today["gaps_fixed"], 1)
        self.assertEqual(today["longest_gap_seconds"], 41)
        self.assertEqual(today["gap_seconds"], 41)
        self.assertEqual(today["active_since"], "2026-12-02T14:01:53-05:00")
        states = [seg["state"] for seg in today["workspaces"][0]["segments"]]
        self.assertEqual(states, ["active", "gap", "active"])

    def test_an_open_gap_is_not_fixed(self) -> None:
        now = datetime(2026, 12, 2, 14, 2, tzinfo=ZONE)
        today = activity.build_today(AWAY_AND_BACK[:3], ["Acme"], now)
        assert today is not None
        self.assertEqual((today["gaps"], today["gaps_fixed"]), (1, 0))
        self.assertIsNone(today["active_since"])

    def test_pausing_turns_every_workspace_off(self) -> None:
        entries = AWAY_AND_BACK + [entry("15:00:00", "mode: paused until resumed", workspace="")]
        now = datetime(2026, 12, 2, 16, 0, tzinfo=ZONE)
        today = activity.build_today(entries, ["Acme"], now)
        assert today is not None
        self.assertEqual(today["workspaces"][0]["segments"][-1]["state"], "off")
        self.assertIsNone(today["active_since"])

    def test_silence_after_a_heartbeat_shows_as_off(self) -> None:
        # Heartbeats until 10:30, then nothing until 13:00 (the computer slept).
        entries = [
            entry("10:00:00", "presence is active"),
            entry("10:15:00", "presence still active"),
            entry("10:30:00", "presence still active"),
            entry("13:00:00", "presence still active"),
        ]
        now = datetime(2026, 12, 2, 13, 5, tzinfo=ZONE)
        today = activity.build_today(entries, ["Acme"], now)
        assert today is not None
        segments = today["workspaces"][0]["segments"]
        self.assertEqual([seg["state"] for seg in segments], ["active", "off", "active"])
        self.assertEqual(segments[1]["from"], "2026-12-02T10:45:00-05:00")
        self.assertEqual(segments[1]["to"], "2026-12-02T13:00:00-05:00")
        self.assertEqual(today["active_since"], "2026-12-02T13:00:00-05:00")

    def test_silence_up_to_now_shows_as_off(self) -> None:
        entries = [entry("10:00:00", "presence is active"), entry("10:15:00", "presence still active")]
        now = datetime(2026, 12, 2, 12, 0, tzinfo=ZONE)
        today = activity.build_today(entries, ["Acme"], now)
        assert today is not None
        self.assertEqual(today["workspaces"][0]["segments"][-1]["state"], "off")
        self.assertIsNone(today["active_since"])

    def test_without_heartbeats_silence_means_nothing(self) -> None:
        # Older daemons write no heartbeats: a quiet afternoon stays active.
        now = datetime(2026, 12, 2, 18, 0, tzinfo=ZONE)
        today = activity.build_today([entry("10:00:00", "presence is active")], ["Acme"], now)
        assert today is not None
        self.assertEqual([seg["state"] for seg in today["workspaces"][0]["segments"]], ["active"])

    def test_heartbeats_are_never_listed(self) -> None:
        feed = activity.build_feed([entry("10:00:00", "presence is active"), entry("10:15:00", "presence still active")])
        self.assertEqual([item["text"] for item in feed], ["presence is active"])

    def test_nothing_known_today_gives_none(self) -> None:
        now = datetime(2026, 12, 2, 16, 0, tzinfo=ZONE)
        self.assertIsNone(activity.build_today([], ["Acme"], now))


if __name__ == "__main__":
    unittest.main()
