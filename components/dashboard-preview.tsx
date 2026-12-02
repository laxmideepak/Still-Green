"use client";

// The dashboard with sample data, shown until a daemon is connected. Every
// control works, but only on the sample data in this tab; nothing is sent.

import { useMemo, useRef, useState } from "react";
import { DashboardView, type DashboardApi, type DashboardNotice, type SchedulePayload } from "./dashboard-kit";
import { Button } from "./ui";
import type { ActivityEntry, ActivityFeedItem, ActivityToday, DaemonState, Diagnostics, WorkspaceState } from "@/lib/bridge";
import { DAYS, clockFromHHMM, daysSummary } from "@/lib/dashboard";
// The sample shows the real current version, so it never goes out of date.
import packageInfo from "@/package.json";

const SAMPLE_HOST = "127.0.0.1:8765";

function pad(value: number) {
  return String(value).padStart(2, "0");
}

function iso(date: Date) {
  return date.toISOString();
}

function hhmm(date: Date) {
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function ymd(date: Date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function minutesAgo(now: Date, minutes: number) {
  return new Date(now.getTime() - minutes * 60000);
}

function entry(at: Date, text: string, tone: ActivityEntry["tone"], workspace = ""): ActivityEntry {
  return { date: ymd(at), time: hhmm(at), at: iso(at), workspace, text, tone, level: "INFO" };
}

/** A sample reconnect: Slack showed the person away (or the connection dropped), then it was fixed. */
function reconnect(at: Date, cause: "away" | "dropped", seconds: number, workspace: string): ActivityFeedItem {
  const later = (s: number) => new Date(at.getTime() + s * 1000);
  const steps =
    cause === "away"
      ? [
          entry(at, "presence is away; reconnecting to reset it", "amber", workspace),
          entry(later(1), "connected to Slack WebSocket (reconnect)", "green", workspace),
          entry(later(2), "received hello from Slack", "muted", workspace),
          entry(later(seconds), "presence is active", "green", workspace),
        ]
      : [
          entry(at, "WebSocket closed (code 1006); will reconnect", "amber", workspace),
          entry(later(seconds - 1), "connected to Slack WebSocket (reconnect)", "green", workspace),
          entry(later(seconds), "received hello from Slack", "muted", workspace),
        ];
  return {
    kind: "reconnect",
    cause,
    workspace,
    date: ymd(at),
    time: hhmm(at),
    at: iso(at),
    end_at: iso(later(seconds)),
    seconds,
    ongoing: false,
    summary: cause === "away" ? `Away for ${seconds} s, then fixed` : `Connection dropped for ${seconds} s`,
    tone: "muted",
    steps,
  };
}

/** Sample "today": Acme active with one short gap, Northwind paused a while ago. */
function sampleToday(now: Date): ActivityToday {
  const start = minutesAgo(now, 141);
  const gapStart = minutesAgo(now, 95);
  const gapEnd = new Date(gapStart.getTime() + 41000);
  const paused = minutesAgo(now, 48);
  const active = (now.getTime() - start.getTime()) / 1000 - 41 + (paused.getTime() - start.getTime()) / 1000;
  return {
    start: iso(start),
    end: iso(now),
    workspaces: [
      {
        workspace: "Acme Corp",
        segments: [
          { from: iso(start), to: iso(gapStart), state: "active" },
          { from: iso(gapStart), to: iso(gapEnd), state: "gap" },
          { from: iso(gapEnd), to: iso(now), state: "active" },
        ],
      },
      {
        workspace: "Northwind Studio",
        segments: [
          { from: iso(start), to: iso(paused), state: "active" },
          { from: iso(paused), to: iso(now), state: "off" },
        ],
      },
    ],
    active_seconds: Math.round(active),
    gap_seconds: 41,
    active_percent: Math.round((1000 * active) / (active + 41)) / 10,
    gaps: 1,
    gaps_fixed: 1,
    longest_gap_seconds: 41,
    active_since: iso(gapEnd),
  };
}

function scheduleSummary(schedule: Pick<SchedulePayload, "mode" | "active_days" | "start_time" | "end_time">) {
  if (schedule.mode === "always") return "always on";
  return `${daysSummary(schedule.active_days).toLowerCase()}, ${clockFromHHMM(schedule.start_time)} to ${clockFromHHMM(schedule.end_time)}`;
}

/**
 * Sample state: two workspaces, a few recent events, and a schedule that
 * agrees with the real clock. During weekday work hours it is a 9 to 5
 * schedule that ends at 5 PM; at any other time it is always on, so the
 * sample never claims a schedule that has already ended.
 */
function sampleState(): DaemonState {
  const now = new Date();
  const end = new Date(now);
  end.setHours(17, 0, 0, 0);
  const weekday = now.getDay() >= 1 && now.getDay() <= 5;
  const workHours = weekday && now.getHours() >= 9 && now.getTime() < end.getTime();
  const workspaces: WorkspaceState[] = [
    {
      team_id: "T01SAMPLE",
      name: "Acme Corp",
      user_id: "U01SAMPLE",
      paused: false,
      status: "active",
      connected: true,
      reason: "",
      last_presence: "active",
      last_error: null,
      stats: { pings: 412, presence_checks: 96, reconnects: 1 },
      auth: "ok",
      presence: "active",
      presence_verified_at: iso(new Date(now.getTime() - 40000)),
      last_error_info: null,
    },
    {
      team_id: "T02SAMPLE",
      name: "Northwind Studio",
      user_id: "U02SAMPLE",
      paused: true,
      status: "paused",
      connected: false,
      reason: "paused",
      last_presence: null,
      last_error: null,
      stats: {},
      auth: "ok",
      presence: "unknown",
      presence_verified_at: null,
      last_error_info: null,
    },
  ];
  return settle({
    ok: true,
    app: "stillgreen",
    version: packageInfo.version,
    server_time: iso(now),
    daemon: {
      running: true,
      pid: 4242,
      started_at: iso(new Date(now.getTime() - (6 * 24 + 3) * 3600000)),
      updated_at: iso(now),
      stopped_at: null,
    },
    schedule: {
      mode: workHours ? "scheduled" : "always",
      active_days: DAYS.slice(0, 5).map((day) => day.key),
      start_time: "09:00",
      end_time: "17:00",
      timezone: "local",
      summary: workHours ? `weekdays, ${clockFromHHMM("09:00")} to ${clockFromHHMM("17:00")}` : "always on",
      active: true,
      next_change: workHours ? iso(end) : null,
    },
    paused: false,
    pause_until: null,
    stay_active: false,
    stay_until: null,
    workspaces,
    connected_count: 1,
    activity: [
      entry(minutesAgo(now, 2), "Presence is active", "green", "Acme Corp"),
      entry(minutesAgo(now, 48), "Paused Northwind Studio", "amber"),
      entry(minutesAgo(now, 95), "Reconnected to Slack after a network change", "amber", "Acme Corp"),
      entry(minutesAgo(now, 140), "Connected to Slack", "green", "Acme Corp"),
      entry(minutesAgo(now, 141), workHours ? "mode: inside schedule" : "mode: always on", "muted"),
    ],
    activity_feed: [
      { ...entry(minutesAgo(now, 48), "Paused Northwind Studio", "amber"), kind: "event" },
      reconnect(minutesAgo(now, 95), "away", 41, "Acme Corp"),
      reconnect(minutesAgo(now, 120), "dropped", 12, "Acme Corp"),
      { ...entry(minutesAgo(now, 140), "Connected to Slack", "green", "Acme Corp"), kind: "event" },
      { ...entry(minutesAgo(now, 141), workHours ? "mode: inside schedule" : "mode: always on", "muted"), kind: "event" },
    ],
    activity_today: sampleToday(now),
    config_error: null,
    health: { daemon: true, slack_reachable: true, checked_at: iso(now) },
  });
}

/** Sample "Check my setup" results: the same checks a real Stillgreen runs. */
function sampleDiagnostics(): Diagnostics {
  const pass = (id: string, label: string, detail: string) => ({ id, label, status: "pass" as const, detail, action: "" });
  return {
    generated_at: new Date().toISOString(),
    checks: [
      pass("python", "Python", "Python 3.12 (sample)."),
      pass("daemon", "Stillgreen running", "Running for 6 days."),
      pass("config", "Settings file", "Read without problems."),
      pass("permissions", "File permissions", "Only your user can read the saved Slack login."),
      pass("dns", "Find slack.com", "slack.com was found."),
      pass("tls", "Secure connection to Slack", "Slack's certificate is trusted."),
      { id: "proxy", label: "Proxy", status: "skip" as const, detail: "No proxy is set.", action: "" },
      pass("clock", "Clock", "This computer's clock is right."),
      pass("workspaces", "Slack login", "Slack accepts the login for 2 workspaces."),
      pass("presence", "Presence confirmed", "Slack confirmed you as active 40 s ago."),
    ],
  };
}

const SAMPLE_REPORT = `Stillgreen diagnostics report (SAMPLE from the website preview)

This is sample data. Connect your own Stillgreen and click Download report
to get a real report. Real reports never contain Slack tokens, cookies or
your access code.
`;

/** Work out each workspace's status the way the daemon would. */
function settle(state: DaemonState): DaemonState {
  const pausedAll = state.paused && !state.stay_active;
  const workspaces = state.workspaces.map((workspace) => {
    const off = workspace.paused || pausedAll;
    return {
      ...workspace,
      status: off ? "paused" : "active",
      connected: !off,
      last_presence: off ? null : "active",
      presence: off ? ("unknown" as const) : ("active" as const),
      presence_verified_at: off ? workspace.presence_verified_at ?? null : new Date(Date.now() - 40000).toISOString(),
    };
  });
  return {
    ...state,
    server_time: new Date().toISOString(),
    workspaces,
    connected_count: workspaces.filter((item) => item.connected).length,
  };
}

function later<T>(value: T): Promise<T> {
  return new Promise((resolve) => window.setTimeout(() => resolve(value), 250));
}

type Props = {
  /** Replaces the "Preview mode" banner, e.g. while checking a saved daemon. */
  notice?: DashboardNotice;
  onConnect: () => void;
};

export function DashboardPreview({ notice, onConnect }: Props) {
  const [state, setState] = useState<DaemonState>(sampleState);

  // The view hands each result back through onState, so read the latest here.
  const latest = useRef(state);
  latest.current = state;

  const api = useMemo<DashboardApi>(() => {
    const nameOf = (current: DaemonState, teamId?: string) =>
      current.workspaces.find((item) => item.team_id === teamId)?.name ?? "a workspace";

    // Apply a change to the latest sample state and log it, after a short wait
    // so buttons show their busy state like they do with a real daemon.
    const apply = (
      change: (current: DaemonState) => DaemonState,
      text: (current: DaemonState) => string,
      tone: ActivityEntry["tone"],
    ) => {
      const current = latest.current;
      const changed = change(current);
      const added = entry(new Date(), text(current), tone);
      return later(
        settle({
          ...changed,
          activity: [added, ...changed.activity].slice(0, 30),
          activity_feed: [{ ...added, kind: "event" as const }, ...(changed.activity_feed || [])].slice(0, 40),
        }),
      );
    };

    return {
      pause: ({ duration, workspace }) =>
        apply(
          (current) =>
            workspace
              ? {
                  ...current,
                  workspaces: current.workspaces.map((item) =>
                    item.team_id === workspace ? { ...item, paused: true } : item,
                  ),
                }
              : {
                  ...current,
                  paused: true,
                  pause_until: duration ? new Date(Date.now() + 3600000).toISOString() : null,
                },
          (current) =>
            workspace
              ? `Paused ${nameOf(current, workspace)}`
              : duration
                ? "Paused all workspaces for 1 hour"
                : "Paused all workspaces",
          "amber",
        ),
      resume: ({ workspace }) =>
        apply(
          (current) =>
            workspace
              ? {
                  ...current,
                  workspaces: current.workspaces.map((item) =>
                    item.team_id === workspace ? { ...item, paused: false } : item,
                  ),
                }
              : {
                  ...current,
                  paused: false,
                  pause_until: null,
                },
          (current) => (workspace ? `Resumed ${nameOf(current, workspace)}` : "Resumed all workspaces"),
          "green",
        ),
      stay: (choice) => {
        if (choice === null) {
          return apply(
            (current) => ({ ...current, stay_active: false, stay_until: null }),
            () => "Keep me online ended",
            "muted",
          );
        }
        const minutes: Record<string, number> = { "30m": 30, "1h": 60, "2h": 120, "3h": 180 };
        const until =
          typeof choice === "string" ? new Date(Date.now() + (minutes[choice] ?? 60) * 60000) : choice.until;
        return apply(
          (current) => ({ ...current, stay_active: true, stay_until: until.toISOString() }),
          () => "Keep me online started",
          "green",
        );
      },
      saveSchedule: (payload) =>
        apply(
          (current) => ({
            ...current,
            schedule: { ...current.schedule, ...payload, summary: scheduleSummary(payload) },
          }),
          () => "Schedule saved",
          "muted",
        ),
      removeWorkspace: (teamId) =>
        apply(
          (current) => ({
            ...current,
            workspaces: current.workspaces.filter((item) => item.team_id !== teamId),
          }),
          (current) => `Removed ${nameOf(current, teamId)}`,
          "muted",
        ),
      diagnostics: () => new Promise((resolve) => window.setTimeout(() => resolve(sampleDiagnostics()), 600)),
      report: () =>
        later({
          blob: new Blob([SAMPLE_REPORT], { type: "text/plain;charset=utf-8" }),
          filename: "stillgreen-diagnostics-sample.txt",
        }),
    };
  }, []);

  const banner: DashboardNotice = notice ?? {
    tone: "info",
    title: "Preview mode · sample data",
    body: "This is a demo. Nothing here is your real Slack status, and nothing you click is sent anywhere. Connect your Stillgreen to see your own. Stillgreen is free and runs on your own computer or your own server.",
    actions: (
      <>
        <Button variant="primary" size="sm" onClick={onConnect}>
          Connect Stillgreen
        </Button>
        <Button size="sm" href="/setup">
          Set it up
        </Button>
      </>
    ),
  };

  return (
    <DashboardView
      preview
      state={state}
      api={api}
      onState={setState}
      lastOkAt={null}
      daemonUrl={`http://${SAMPLE_HOST}`}
      host={SAMPLE_HOST}
      accessCode=""
      notices={[banner]}
      onConnect={onConnect}
    />
  );
}
