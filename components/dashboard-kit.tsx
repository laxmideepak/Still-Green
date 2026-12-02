"use client";

// The dashboard layout, shared by the live dashboard and the preview. Both
// pass a DaemonState and a DashboardApi; the preview's API changes sample
// data in memory, the live one calls the daemon (lib/bridge.ts).

import Link from "next/link";
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { Brand, BrandMark } from "./brand";
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpRight,
  Check,
  ChevronDown,
  Copy,
  Eye,
  EyeOff,
  Lock,
  Pause,
  Signal,
  Play,
  Plus,
  Puzzle,
  Refresh,
  Trash,
} from "./icons";
import {
  Badge,
  Banner,
  Button,
  Card,
  CardBody,
  CardFooter,
  CardHeader,
  ChipGroup,
  ConfirmDialog,
  Dialog,
  EmptyState,
  Field,
  IconButton,
  Input,
  SegmentedControl,
  Skeleton,
  TimeInput,
  copyText,
  cx,
  useToast,
  type BannerTone,
} from "./ui";
import {
  errorInfo,
  saveBlob,
  scheduleTimezone,
  todayAt,
  type ActivityEntry,
  type ActivityFeedItem,
  type ActivityToday,
  type DaemonState,
  type Diagnostics,
  type WorkspaceState,
} from "@/lib/bridge";
import { DiagnosticsCard, HonestyNote, ProblemText, SetupChecklist, StatusSignals, type DiagnosticsView } from "./dashboard-health";
import {
  DAYS,
  STAY_CHOICES,
  WEEKDAY_KEYS,
  activityDate,
  activityLine,
  afterStay,
  ago,
  atWhen,
  avatarTone,
  browserTimezone,
  clock,
  clockFromHHMM,
  dayHeading,
  daysSummary,
  defaultUntil,
  duration,
  initial,
  isOvernight,
  knownTimezone,
  longDate,
  modeLabel,
  needsSetupHelp,
  needsYou,
  nextChangeText,
  onlineCount,
  presenceSummary,
  brandMood,
  setupSteps,
  since,
  spanText,
  statusSignals,
  weeklyHours,
  when,
  workspaceBadge,
  workspaceNote,
  workspaceProblem,
  type StayChoice,
} from "@/lib/dashboard";
import { GITHUB_URL } from "@/lib/site";
import styles from "./dashboard-kit.module.css";

export type SchedulePayload = {
  mode: "always" | "manual" | "scheduled";
  active_days: string[];
  start_time: string;
  end_time: string;
  timezone: string;
};

/** What the dashboard can ask for. Each call returns the new state or throws. */
export type DashboardApi = {
  pause: (payload: { duration?: string; workspace?: string }) => Promise<DaemonState>;
  resume: (payload: { workspace?: string }) => Promise<DaemonState>;
  stay: (choice: string | { until: Date } | null) => Promise<DaemonState>;
  saveSchedule: (payload: SchedulePayload) => Promise<DaemonState>;
  removeWorkspace: (teamId: string) => Promise<DaemonState>;
  /** Check my setup (GET /api/diagnostics). */
  diagnostics: () => Promise<Diagnostics>;
  /** The redacted setup report as a file. */
  report: () => Promise<{ blob: Blob; filename: string }>;
};

export type DashboardNotice = {
  tone: BannerTone;
  title: ReactNode;
  body?: ReactNode;
  actions?: ReactNode;
};

type ViewProps = {
  state: DaemonState;
  api: DashboardApi;
  /** Called with the state a successful action returned. */
  onState: (next: DaemonState) => void;
  preview?: boolean;
  /** The saved state is old because the daemon stopped answering. */
  unreachable?: boolean;
  /** When the daemon last answered (ms). */
  lastOkAt: number | null;
  /** Daemon base URL, e.g. http://127.0.0.1:8765. */
  daemonUrl: string;
  host: string;
  accessCode: string;
  notices?: DashboardNotice[];
  /** Live: forget the daemon. */
  onDisconnect?: () => void;
  /** Preview: open the connect dialog. */
  onConnect?: () => void;
};

// ------------------------------------------------------------------ helpers


/** A ticking clock for countdowns and "12 s ago" labels. */
function useNow(intervalMs = 10000) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), intervalMs);
    return () => window.clearInterval(timer);
  }, [intervalMs]);
  return now;
}

type Runner = <T extends DaemonState>(
  key: string,
  call: () => Promise<T>,
  success: (next: T) => { title: string; description?: string },
) => Promise<T | null>;

/** "SG-E2E1-TEST-CODE" -> "SG-••••-••••-••••". Same as the control page. */
function maskCode(code: string) {
  const body = (code || "SG-XXXX-XXXX-XXXX").replace(/^SG-/i, "");
  return `SG-${body.replace(/[^-]/g, "•")}`;
}

// ------------------------------------------------------------------ top bar

function TopBar({
  host,
  version,
  preview,
  unreachable,
  mood,
  onDisconnect,
  onConnect,
}: {
  host: string;
  version: string;
  preview?: boolean;
  unreachable?: boolean;
  mood: "on" | "off";
  onDisconnect?: () => void;
  onConnect?: () => void;
}) {
  return (
    <header className={styles.topbar}>
      <div className={cx("container", styles.topbarInner)}>
        {/* The mark follows the live status; the status card says it in words. */}
        <Brand size="sm" mood={mood} />
        <span className={styles.crumbSep} aria-hidden="true">
          /
        </span>
        <span className={styles.crumb}>Dashboard</span>
        {preview ? (
          <span className={styles.hostPill} data-tone="demo">
            <span className={styles.hostDot} aria-hidden="true" />
            Demo<span className={styles.demoDetail}> · sample data</span>
          </span>
        ) : (
          <span
            className={styles.hostPill}
            data-tone={unreachable ? "warning" : "success"}
            title={unreachable ? `Can't reach ${host}` : `Connected to ${host}`}
          >
            <span className={styles.hostDot} aria-hidden="true" />
            <span className="visually-hidden">{unreachable ? "Can't reach Stillgreen at" : "Connected to Stillgreen at"}</span>
            <span className={cx("mono", styles.hostName)}>{host}</span>
            {version && <span className={cx("mono", styles.hostVersion)}>v{version}</span>}
          </span>
        )}
        <div className={styles.topbarActions}>
          <Button href="/setup" variant="ghost" size="sm" className={styles.hideSmall}>
            Setup guide
          </Button>
          {preview ? (
            <Button size="sm" onClick={onConnect}>
              Connect Stillgreen
            </Button>
          ) : (
            <Button variant="ghost" size="sm" onClick={onDisconnect}>
              Disconnect
            </Button>
          )}
        </div>
      </div>
    </header>
  );
}

// ------------------------------------------------------------------ status card

function StatusCard({
  state,
  unreachable,
  lastOkAt,
  now,
  busy,
  run,
  api,
  preview,
}: {
  state: DaemonState;
  unreachable: boolean;
  lastOkAt: number | null;
  now: number;
  busy: string;
  run: Runner;
  api: DashboardApi;
  preview?: boolean;
}) {
  const summary = presenceSummary(state, unreachable, now);
  const signals = statusSignals(state, { unreachable, now, lastOkAt });
  const celebrate = useCelebration(signals.find((signal) => signal.id === "presence")?.tone === "pass");
  const total = state.workspaces.length;
  const today = state.activity_today;
  // Same rule as the Today summary: a share only after 10 minutes tracked.
  const percent =
    today && (today.active_seconds || 0) + (today.gap_seconds || 0) >= 600 ? today.active_percent : null;

  const pauseFor = () =>
    run("pause-all", () => api.pause({ duration: "1h" }), (next) => ({
      title: "Paused for 1 hour",
      description:
        next.stay_active && next.stay_until
          ? `Keep me online is on until ${when(next.stay_until)}, so the pause starts after that.`
          : `Stillgreen starts again ${atWhen(next.pause_until)}.`,
    }));
  const pauseUntil = () =>
    run("pause-all-open", () => api.pause({}), (next) => ({
      title: "Paused until you resume",
      description: next.stay_active
        ? "Keep me online is still on. The pause starts when it ends."
        : "Slack will set you away as usual.",
    }));
  const resumeAll = () =>
    run("resume-all", () => api.resume({}), () => ({
      title: "Resumed",
      description: "Stillgreen is helping keep you active again.",
    }));

  return (
    <Card
      plain
      className={styles.status}
      data-tone={summary.tone}
      data-preview={preview || undefined}
      data-celebrate={celebrate || undefined}
      aria-labelledby="status-title"
    >
      {preview && (
        <p className={styles.demoStrip}>
          <span className={styles.demoDot} aria-hidden="true" />
          <span>Sample data, not your real Slack status.</span>
        </p>
      )}
      <div className={styles.statusMain}>
        <span className={styles.mascot} data-tone={summary.tone} aria-hidden="true">
          <BrandMark mood={brandMood(state, unreachable, now)} className={styles.mascotMark} />
        </span>
        <div className={styles.statusText}>
          <h2 id="status-title" className={styles.statusTitle}>
            <span>{summary.title}</span>
            {summary.detail && (
              <>
                <span className={styles.statusSep}> · </span>
                <span className={styles.statusDetail}>{summary.detail}</span>
              </>
            )}
          </h2>
          <p className={styles.statusDescription}>{summary.description}</p>
          {total > 0 && (
            <div className={styles.statusActions}>
              {state.paused ? (
                <Button
                  variant="primary"
                  size="sm"
                  icon={<Play fill="currentColor" />}
                  loading={busy === "resume-all"}
                  disabled={Boolean(busy) && busy !== "resume-all"}
                  onClick={resumeAll}
                >
                  Resume all
                </Button>
              ) : (
                <>
                  <Button
                    size="sm"
                    icon={<Pause fill="currentColor" />}
                    loading={busy === "pause-all"}
                    disabled={Boolean(busy) && busy !== "pause-all"}
                    onClick={pauseFor}
                  >
                    Pause 1 h
                  </Button>
                  <Button
                    size="sm"
                    loading={busy === "pause-all-open"}
                    disabled={Boolean(busy) && busy !== "pause-all-open"}
                    onClick={pauseUntil}
                  >
                    Pause until I resume
                  </Button>
                </>
              )}
            </div>
          )}
        </div>
        {typeof percent === "number" && <TodayRing percent={percent} />}
      </div>
      <StatusSignals signals={signals} />
      <dl className={styles.stats}>
        <div>
          <dt>Online now</dt>
          <dd>{unreachable ? "Unknown" : total ? `${onlineCount(state)} of ${total}` : "None yet"}</dd>
        </div>
        <div>
          <dt>Mode</dt>
          <dd>{modeLabel(state)}</dd>
        </div>
        <div>
          <dt>Next change</dt>
          <dd>{nextChangeText(state, now)}</dd>
        </div>
        <div>
          <dt>Last update</dt>
          <dd>{lastOkAt ? ago(lastOkAt, now) : "Sample"}</dd>
        </div>
      </dl>
    </Card>
  );
}

/**
 * True for a moment when Slack first confirms the person as active while the
 * page is open, for example right after setup. Once per page load.
 */
function useCelebration(confirmed: boolean): boolean {
  const [on, setOn] = useState(false);
  const seen = useRef({ was: confirmed, done: false });
  useEffect(() => {
    const memory = seen.current;
    const fresh = confirmed && !memory.was && !memory.done;
    memory.was = confirmed;
    if (!fresh) return;
    memory.done = true;
    setOn(true);
    const timer = window.setTimeout(() => setOn(false), 2600);
    return () => window.clearTimeout(timer);
  }, [confirmed]);
  return on;
}

/** Share of today shown as active, as a ring that fills on load. */
function TodayRing({ percent }: { percent: number }) {
  const gradient = `ring-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const clamped = Math.max(0, Math.min(100, percent));
  return (
    <div className={styles.ring} style={{ "--p": clamped } as React.CSSProperties}>
      <svg viewBox="0 0 120 120" aria-hidden="true" focusable="false">
        <defs>
          <linearGradient id={gradient} x1="0" y1="1" x2="1" y2="0">
            <stop offset="0" stopColor="#a3e635" />
            <stop offset="1" stopColor="#10b981" />
          </linearGradient>
        </defs>
        <circle className={styles.ringTrack} cx="60" cy="60" r="52" />
        <circle className={styles.ringFill} cx="60" cy="60" r="52" pathLength="100" stroke={`url(#${gradient})`} />
      </svg>
      <p className={styles.ringText}>
        <strong>{Math.floor(clamped)}%</strong>
        <span>active today</span>
      </p>
    </div>
  );
}

// ------------------------------------------------------------------ keep me online

function KeepOnlineCard({
  state,
  now,
  busy,
  run,
  api,
}: {
  state: DaemonState;
  now: number;
  busy: string;
  run: Runner;
  api: DashboardApi;
}) {
  const active = state.stay_active;
  const [pick, setPick] = useState<StayChoice | "until" | null>(active ? null : "1h");
  const [untilTime, setUntilTime] = useState(() => defaultUntil());
  const [untilError, setUntilError] = useState("");
  const untilId = useId();

  // A finished change anywhere on the page clears an old "Pick a time" error,
  // and an emptied Until field goes back to a sensible pick.
  const stamp = JSON.stringify([state.paused, state.pause_until, state.stay_until, state.schedule, state.workspaces.map((w) => w.paused)]);
  const lastStamp = useRef(stamp);
  useEffect(() => {
    if (lastStamp.current === stamp) return;
    lastStamp.current = stamp;
    setUntilError((error) => {
      if (error) {
        setUntilTime((value) => value || defaultUntil());
        setPick((value) => (value === "until" ? (active ? null : "1h") : value));
      }
      return "";
    });
  }, [stamp, active]);

  // After the override starts or ends, reset the picker for the next time.
  const wasActive = useRef(active);
  useEffect(() => {
    if (wasActive.current !== active) {
      wasActive.current = active;
      setPick(active ? null : "1h");
      setUntilError("");
    }
  }, [active]);

  const choice = STAY_CHOICES.find((item) => item.value === pick);
  const untilDate = pick === "until" ? todayAt(untilTime) : null;
  const endsAt = choice ? now + choice.minutes * 60000 : untilDate ? untilDate.getTime() : null;
  const label = choice
    ? `Keep on for ${choice.label}`
    : pick === "until"
      ? `Keep on until ${untilTime ? clockFromHHMM(untilTime) : "…"}`
      : "Keep on";

  function start() {
    if (pick === "until") {
      const until = todayAt(untilTime);
      if (!until) {
        setUntilError("Pick a time.");
        return;
      }
      setUntilError("");
      void run("stay", () => api.stay({ until }), () => ({
        title: "Staying online",
        description: `Until ${when(until)}`,
      }));
      return;
    }
    if (!choice) return;
    void run("stay", () => api.stay(choice.value), (next) => ({
      title: "Staying online",
      description: `Until ${when(next.stay_until) || `${choice.long} from now`}`,
    }));
  }

  function cancel() {
    void run("stay-cancel", () => api.stay(null), () => ({
      title: "Keep me online is off",
      description: "Your normal settings apply again.",
    }));
  }

  const left = active && state.stay_until ? Date.parse(state.stay_until) - now : NaN;

  return (
    <Card plain aria-labelledby="keep-title">
      <CardHeader
        titleId="keep-title"
        title="Keep me online"
        description="Stay active for a while, even outside your schedule or during a pause. It ends on its own."
        actions={active ? <Badge tone="success" dot>On</Badge> : undefined}
      />
      <CardBody>
        <div className={styles.keepRow}>
          <ChipGroup
            label="Keep me online for"
            value={pick === "until" ? null : pick}
            onChange={(value) => {
              setPick(value);
              setUntilError("");
            }}
            options={STAY_CHOICES.map((item) => ({ value: item.value, label: item.label, ariaLabel: item.long }))}
          />
          <span className={styles.vsep} aria-hidden="true" />
          <div className={styles.untilGroup} data-active={pick === "until"}>
            <label htmlFor={untilId} className={styles.untilLabel}>
              Until
            </label>
            <TimeInput
              id={untilId}
              size="sm"
              value={untilTime}
              className={styles.untilInput}
              aria-invalid={untilError ? true : undefined}
              aria-describedby={untilError ? `${untilId}-error` : undefined}
              onFocus={() => setPick("until")}
              onChange={(event) => {
                setUntilTime(event.target.value);
                setPick("until");
                setUntilError("");
              }}

            />
            <span className={styles.untilLabel}>today</span>
          </div>
        </div>
        {untilError && (
          <p className={styles.fieldError} id={`${untilId}-error`} role="alert">
            {untilError}
          </p>
        )}
      </CardBody>
      <CardFooter className={styles.keepFoot}>
        <span className={styles.keepNote}>
          {active && state.stay_until ? (
            <>
              Stillgreen is helping until <strong>{when(state.stay_until, now)}</strong>
              {Number.isFinite(left) && left > 0 && <> · {duration(left)} left</>}.
            </>
          ) : active ? (
            <>Keep me online is on.</>
          ) : endsAt ? (
            <>
              Stillgreen keeps helping until <strong>{when(endsAt)}</strong>, {afterStay(state)}.
            </>
          ) : (
            <>Pick how long to keep helping.</>
          )}
        </span>
        <div className={styles.footActions}>
          {active && (
            <Button
              size="sm"
              onClick={cancel}
              loading={busy === "stay-cancel"}
              disabled={Boolean(busy) && busy !== "stay-cancel"}
            >
              Cancel
            </Button>
          )}
          {(!active || pick) && (
            <Button
              variant="primary"
              size="sm"
              onClick={start}
              loading={busy === "stay"}
              disabled={!pick || (Boolean(busy) && busy !== "stay")}
            >
              {label}
            </Button>
          )}
        </div>
      </CardFooter>
    </Card>
  );
}

// ------------------------------------------------------------------ workspaces

/** The workspace row's id, so the "Needs you" card can jump to it. */
function workspaceRowId(teamId: string) {
  return `ws-${String(teamId).replace(/[^A-Za-z0-9_-]/g, "")}`;
}

function WorkspaceRow({
  workspace,
  state,
  unreachable,
  busy,
  onPause,
  onResume,
  onRemove,
}: {
  workspace: WorkspaceState;
  state: DaemonState;
  unreachable: boolean;
  busy: string;
  onPause: () => void;
  onResume: () => void;
  onRemove: () => void;
}) {
  const nameId = useId();
  const badge = workspaceBadge(workspace, state, unreachable);
  const problem = workspace.status === "active" && !workspace.last_error_info ? null : workspaceProblem(workspace);
  const pauseKey = `pause-${workspace.team_id}`;
  const resumeKey = `resume-${workspace.team_id}`;
  return (
    <li className={styles.wsRow} id={workspaceRowId(workspace.team_id)} tabIndex={-1}>
      <span className={styles.avatar} data-tone={avatarTone(workspace.team_id)} aria-hidden="true">
        {initial(workspace.name)}
      </span>
      <div className={styles.wsMain}>
        <div className={styles.wsName}>
          <span id={nameId}>{workspace.name}</span>
          <Badge tone={badge.tone} dot>
            {badge.label}
          </Badge>
        </div>
        <div className={styles.wsMeta}>
          <span>{workspaceNote(workspace)}</span>
        </div>
        {problem && <ProblemText info={problem} className={styles.wsProblem} />}
      </div>
      <div className={styles.wsActions}>
        {workspace.paused ? (
          <Button
            size="sm"
            icon={<Play fill="currentColor" />}
            aria-describedby={nameId}
            loading={busy === resumeKey}
            disabled={Boolean(busy) && busy !== resumeKey}
            onClick={onResume}
          >
            Resume
          </Button>
        ) : (
          <Button
            size="sm"
            icon={<Pause fill="currentColor" />}
            aria-describedby={nameId}
            loading={busy === pauseKey}
            disabled={Boolean(busy) && busy !== pauseKey}
            onClick={onPause}
          >
            Pause
          </Button>
        )}
        <Button
          size="sm"
          variant="destructive-ghost"
          icon={<Trash />}
          aria-describedby={nameId}
          disabled={Boolean(busy)}
          onClick={onRemove}
        >
          Remove
        </Button>
      </div>
    </li>
  );
}

function WorkspacesCard({
  state,
  unreachable,
  busy,
  run,
  api,
  onAdd,
}: {
  state: DaemonState;
  unreachable: boolean;
  busy: string;
  run: Runner;
  api: DashboardApi;
  onAdd: () => void;
}) {
  const [removing, setRemoving] = useState<WorkspaceState | null>(null);
  const headingRef = useRef<HTMLDivElement>(null);
  const total = state.workspaces.length;
  const online = onlineCount(state);

  async function confirmRemove() {
    if (!removing) return;
    const target = removing;
    const next = await run(`remove-${target.team_id}`, () => api.removeWorkspace(target.team_id), () => ({
      title: `${target.name} removed`,
      description: "Its saved Slack login was deleted from your Stillgreen.",
    }));
    if (next) setRemoving(null);
  }

  return (
    <Card plain aria-labelledby="workspaces-title">
      <div ref={headingRef} tabIndex={-1} className={styles.focusTarget}>
        <CardHeader
          titleId="workspaces-title"
          title="Workspaces"
          description={
            total === 0
              ? "Slack workspaces Stillgreen helps keep active."
              : `${unreachable ? "?" : online} of ${total} online. Your Slack login stays on your Stillgreen.`
          }
          actions={total > 0 ? <Badge className="tnum">{total}</Badge> : undefined}
        />
      </div>
      {total === 0 ? (
        <CardBody>
          {state.config_error ? (
            <EmptyState
              compact
              icon={<AlertTriangle />}
              title="Workspaces can't be read"
              description="They are still in Stillgreen's settings file. Fix the file, and they'll show up here."
            />
          ) : (
            <EmptyState
              compact
              icon={<Puzzle />}
              title="No workspaces yet"
              description="Open Slack in Chrome and click Capture from Slack in the Stillgreen extension."
              actions={
                <Button size="sm" icon={<Plus />} onClick={onAdd} data-focus-after-remove>
                  Add workspace
                </Button>
              }
            />
          )}
        </CardBody>
      ) : (
        <CardBody flush>
          <ul className={styles.wsList}>
            {state.workspaces.map((workspace) => (
              <WorkspaceRow
                key={workspace.team_id}
                workspace={workspace}
                state={state}
                unreachable={unreachable}
                busy={busy}
                onPause={() =>
                  void run(`pause-${workspace.team_id}`, () => api.pause({ workspace: workspace.team_id }), () => ({
                    title: `${workspace.name} paused`,
                    description: "It stays paused until you resume it.",
                  }))
                }
                onResume={() =>
                  void run(`resume-${workspace.team_id}`, () => api.resume({ workspace: workspace.team_id }), () => ({
                    title: `${workspace.name} resumed`,
                    description: "It reconnects in a few seconds.",
                  }))
                }
                onRemove={() => setRemoving(workspace)}
              />
            ))}
          </ul>
        </CardBody>
      )}
      <ConfirmDialog
        open={removing !== null}
        destructive
        title={`Remove ${removing?.name ?? "this workspace"}?`}
        description="Stillgreen will stop working there and delete its saved Slack login. To end that login in Slack too, use Sign out of all other sessions in Slack. You can add the workspace again any time."
        confirmLabel="Remove workspace"
        loading={Boolean(removing) && busy === `remove-${removing?.team_id}`}
        returnFocus={() =>
          document.querySelector<HTMLElement>("[data-focus-after-remove]") ?? headingRef.current
        }
        onConfirm={() => void confirmRemove()}
        onCancel={() => setRemoving(null)}
      />
    </Card>
  );
}

// ------------------------------------------------------------------ schedule

type ScheduleDraft = {
  mode: "always" | "manual" | "scheduled";
  days: string[];
  start: string;
  end: string;
  timezone: string;
};

function draftFrom(schedule: DaemonState["schedule"]): ScheduleDraft {
  return {
    mode: schedule.mode === "scheduled" || schedule.mode === "manual" ? schedule.mode : "always",
    days: DAYS.map((day) => day.key).filter((key) => (schedule.active_days || []).includes(key)),
    start: schedule.start_time || "09:00",
    end: schedule.end_time || "17:00",
    // "local" means the daemon's own clock. Show the zone that will be saved.
    timezone: scheduleTimezone(schedule.timezone || ""),
  };
}

function ScheduleCard({
  state,
  busy,
  run,
  api,
}: {
  state: DaemonState;
  busy: string;
  run: Runner;
  api: DashboardApi;
}) {
  const [draft, setDraft] = useState<ScheduleDraft>(() => draftFrom(state.schedule));
  const [dirty, setDirty] = useState(false);
  const [tried, setTried] = useState(false);
  const browserZone = useMemo(() => browserTimezone(), []);

  // Follow the daemon while nothing is being edited.
  const savedKey = JSON.stringify([
    state.schedule.mode,
    state.schedule.active_days,
    state.schedule.start_time,
    state.schedule.end_time,
    state.schedule.timezone,
  ]);
  useEffect(() => {
    if (!dirty) setDraft(draftFrom(state.schedule));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [savedKey]);

  function update(patch: Partial<ScheduleDraft>) {
    setDirty(true);
    setDraft((previous) => ({ ...previous, ...patch }));
  }

  const { mode, days, start, end, timezone } = draft;
  const scheduled = mode === "scheduled";
  const daysError = scheduled && days.length === 0 ? "Pick at least one day." : "";
  const timeError = !scheduled
    ? ""
    : !start || !end
      ? "Enter a start and an end time."
      : start === end
        ? "The end time must be different from the start time."
        : "";
  const zoneError = timezone.trim() && !knownTimezone(timezone) ? "Unknown time zone. Use a name like America/New_York." : "";
  const invalid = Boolean(daysError || timeError || zoneError);
  // The person has not saved or confirmed hours yet (first run): saving the
  // current choice as it is counts, so the setup checklist can mark it done.
  const unconfirmed = state.schedule.saved === false;
  const hours = weeklyHours(days.length, start, end);
  const hoursText = Number.isInteger(hours) ? `${hours}` : hours.toFixed(1);

  async function save(event?: React.FormEvent) {
    event?.preventDefault();
    setTried(true);
    if (invalid) return;
    const next = await run(
      "schedule",
      () =>
        api.saveSchedule({
          mode,
          active_days: days.length ? days : [...WEEKDAY_KEYS],
          start_time: start,
          end_time: end,
          timezone: scheduleTimezone(timezone),
        }),
      () => ({ title: "Schedule saved", description: "Stillgreen uses it within a few seconds." }),
    );
    if (next) {
      setDirty(false);
      setTried(false);
      setDraft(draftFrom(next.schedule));
    }
  }

  function discard() {
    setDirty(false);
    setTried(false);
    setDraft(draftFrom(state.schedule));
  }

  return (
    <Card plain aria-labelledby="schedule-title">
      <CardHeader
        titleId="schedule-title"
        title="Schedule"
        description="When Stillgreen helps keep you active."
        actions={
          <SegmentedControl
            label="Schedule mode"
            value={mode}
            onChange={(value) => update({ mode: value })}
            options={[
              { value: "always", label: "Always on" },
              { value: "scheduled", label: "Scheduled" },
              { value: "manual", label: "Only when I ask" },
            ]}
          />
        }
        className={styles.scheduleHeader}
      />
      <form onSubmit={save} noValidate className={styles.scheduleForm}>
        <CardBody className={styles.scheduleBody}>
          {scheduled ? (
            <>
              <div className={styles.daysHead}>
                <span className={styles.groupLabel} id="schedule-days-label">
                  Days
                </span>
                <span className={styles.presets}>
                  <button type="button" className={styles.presetLink} onClick={() => update({ days: [...WEEKDAY_KEYS] })}>
                    Weekdays
                  </button>
                  <button
                    type="button"
                    className={styles.presetLink}
                    onClick={() => update({ days: DAYS.map((day) => day.key) })}
                  >
                    Every day
                  </button>
                </span>
              </div>
              <ChipGroup
                multiple
                label="Active days"
                className={styles.days}
                value={days}
                onChange={(value) => update({ days: value })}
                options={DAYS.map((day) => ({ value: day.key, label: day.label, ariaLabel: day.long }))}
              />
              {tried && daysError && (
                <p className={styles.fieldError} role="alert">
                  {daysError}
                </p>
              )}
              <div className={styles.timeGrid}>
                <Field label="Start">
                  <TimeInput value={start} onChange={(event) => update({ start: event.target.value })} />
                </Field>
                <Field label="End" error={tried || (start && end && start === end) ? timeError : undefined}>
                  <TimeInput value={end} onChange={(event) => update({ end: event.target.value })} />
                </Field>
              </div>
              <Field
                label="Time zone"
                hint={
                  browserZone && timezone.trim() !== browserZone
                    ? `This browser is in ${browserZone}. An end before the start runs overnight.`
                    : "Start and end follow this time zone. An end before the start runs overnight."
                }
                error={zoneError || undefined}
              >
                <Input
                  mono
                  value={timezone}
                  spellCheck={false}
                  autoComplete="off"
                  placeholder={browserZone || "America/New_York"}
                  onChange={(event) => update({ timezone: event.target.value })}
                />
              </Field>
              <p className={styles.summary} data-invalid={Boolean(daysError || timeError) || undefined}>
                {daysError || timeError ? (
                  <>
                    <AlertTriangle aria-hidden="true" />
                    {daysError ? "No days picked yet" : "Fix the times above to save"}
                  </>
                ) : (
                  <>
                    <Check aria-hidden="true" />
                    <span>
                      {daysSummary(days)}, {clockFromHHMM(start)} to {clockFromHHMM(end)}
                      {isOvernight(start, end) && " (ends the next day)"} · {hoursText} hours a week
                    </span>
                  </>
                )}
              </p>
            </>
          ) : mode === "manual" ? (
            <p className={styles.alwaysNote}>
              Stillgreen stays off and Slack shows your real status. Use <strong>Keep me online</strong> to stay
              active for 1 hour or until a time you pick. When it ends, Stillgreen turns off on its own.
            </p>
          ) : (
            <p className={styles.alwaysNote}>
              Stillgreen helps keep you active all day, every day, until you pause it. Pick
              <strong> Scheduled </strong>
              to limit it to your work hours.
            </p>
          )}
        </CardBody>
        <CardFooter>
          <span className={styles.saveState} data-dirty={dirty || unconfirmed || undefined}>
            {dirty ? "Unsaved changes" : unconfirmed ? "Not saved yet" : "All changes saved"}
          </span>
          <div className={styles.footActions}>
            {dirty && (
              <Button size="sm" variant="ghost" onClick={discard} disabled={busy === "schedule"}>
                Discard
              </Button>
            )}
            <Button
              type="submit"
              variant={dirty || unconfirmed ? "primary" : "secondary"}
              size="sm"
              loading={busy === "schedule"}
              disabled={!(dirty || unconfirmed) || (Boolean(busy) && busy !== "schedule")}
            >
              {busy === "schedule" ? "Saving" : "Save schedule"}
            </Button>
          </div>
        </CardFooter>
      </form>
    </Card>
  );
}

// ------------------------------------------------------------------ needs you

/** Only when a workspace has a problem Stillgreen can't fix on its own. */
function NeedsYouCard({ state }: { state: DaemonState }) {
  const items = needsYou(state);
  if (items.length === 0) return null;
  const show = (teamId: string) => {
    const row = document.getElementById(workspaceRowId(teamId));
    if (!row) return;
    row.scrollIntoView({ behavior: "smooth", block: "center" });
    row.focus({ preventScroll: true });
  };
  return (
    <Card plain aria-labelledby="needs-title" className={styles.needsCard}>
      <CardHeader
        titleId="needs-title"
        title="Needs you"
        description={
          items.length > 1
            ? `${items.length} workspaces have a problem Stillgreen can't fix on its own.`
            : "Stillgreen can't fix this on its own."
        }
      />
      <ul className={styles.needsList}>
        {items.map(({ workspace, info }) => (
          <li key={workspace.team_id} className={styles.needsItem}>
            <span className={styles.needsIcon} aria-hidden="true">
              <AlertCircle />
            </span>
            <div className={styles.needsText}>
              <p className={styles.needsTitle}>
                <strong>{workspace.name || "Workspace"}</strong>: {info.title}
              </p>
              {info.message && <p className={styles.needsMuted}>{info.message}</p>}
              {info.action && (
                <p className={styles.needsMuted}>
                  <b>What to do:</b> {info.action}
                </p>
              )}
              <div className={styles.needsActions}>
                <Button size="sm" variant="secondary" onClick={() => show(workspace.team_id)}>
                  Show workspace
                </Button>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

// ------------------------------------------------------------------ activity

const ACTIVITY_SHORT = 6;

function entryTime(entry: Pick<ActivityEntry, "at" | "date" | "time">, seconds = false) {
  const at = activityDate(entry);
  const text = !at
    ? entry.time
    : seconds
      ? new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit", second: "2-digit" }).format(at)
      : clock(at);
  return (
    <time className={cx("mono", styles.activityTime)} dateTime={entry.at || `${entry.date}T${entry.time}`}>
      {text}
    </time>
  );
}

/** Today at a glance: how much of the day Slack showed the person as active. */
function TodaySummary({ today }: { today: ActivityToday }) {
  const start = new Date(today.start).getTime();
  const end = new Date(today.end).getTime();
  if (!(end > start)) return null;
  const span = end - start;
  const pct = (iso: string) => Math.min(100, Math.max(0, ((new Date(iso).getTime() - start) / span) * 100));
  const tracked = (today.active_seconds || 0) + (today.gap_seconds || 0);
  const big =
    typeof today.active_percent === "number" && tracked >= 600 ? `${today.active_percent}%` : spanText(today.active_seconds || 0);
  const fixed = today.gaps_fixed || 0;
  const open = (today.gaps || 0) - fixed;
  const sub =
    open > 0
      ? "Slack shows you as away right now. Stillgreen is reconnecting."
      : fixed === 0
        ? "No gaps today."
        : fixed === 1
          ? "1 short gap, fixed by Stillgreen on its own."
          : `${fixed} short gaps, each fixed by Stillgreen on its own.`;
  const named = today.workspaces.length > 1;
  const hour = new Intl.DateTimeFormat(undefined, { hour: "numeric" });
  const ticks = [0, 1, 2, 3, 4].map((i) => {
    if (i === 4) return "now";
    const at = new Date(start + (span * i) / 4);
    return span >= 6 * 3600000 ? hour.format(at) : clock(at);
  });
  const words = { active: "Active", gap: "Short gap", off: "Off, paused or asleep" } as const;

  return (
    <div className={styles.today}>
      <p className={styles.todayHead}>
        <span className={styles.todayBig}>{big}</span> shown as active today
      </p>
      <p className={styles.todaySub}>{sub}</p>
      <div className={styles.tl}>
        {today.workspaces.map((row) => {
          const gaps = row.segments.filter((seg) => seg.state === "gap");
          const label = `${row.workspace || "Workspace"}: ${
            gaps.length
              ? `${gaps.length} ${gaps.length === 1 ? "short gap" : "short gaps"} today, at ${gaps.map((g) => clock(g.from)).join(", ")}`
              : "no gaps today"
          }.`;
          return (
            <div key={row.workspace} className={styles.tlRow}>
              {named && (
                <span className={styles.tlName} aria-hidden="true">
                  {row.workspace}
                </span>
              )}
              <div className={styles.tlTrack} role="img" aria-label={label}>
                {row.segments.map((seg) => {
                  const left = pct(seg.from);
                  return (
                    <span
                      key={`${seg.from}-${seg.state}`}
                      className={styles.tlSeg}
                      data-state={seg.state}
                      style={{ left: `${left}%`, width: `${Math.max(0, pct(seg.to) - left)}%` }}
                      title={`${words[seg.state]}, ${clock(seg.from)} to ${clock(seg.to)}`}
                    />
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
      <div className={cx("mono", styles.tlAxis)} aria-hidden="true">
        {ticks.map((tick, i) => (
          <span key={i}>{tick}</span>
        ))}
      </div>
      <ul className={styles.tlLegend} aria-hidden="true">
        <li>
          <i data-state="active" />
          Active
        </li>
        <li>
          <i data-state="gap" />
          Short gap
        </li>
        <li>
          <i data-state="off" />
          Off, paused or asleep
        </li>
      </ul>
      <dl className={styles.todayStats}>
        <div>
          <dt>Gaps fixed</dt>
          <dd>{fixed}</dd>
        </div>
        <div>
          <dt>Longest gap</dt>
          <dd>{typeof today.longest_gap_seconds === "number" ? spanText(today.longest_gap_seconds) : "None"}</dd>
        </div>
        <div>
          <dt>Active since</dt>
          <dd>{today.active_since ? when(today.active_since) : "Not now"}</dd>
        </div>
      </dl>
    </div>
  );
}

function ActivityEventRow({ entry }: { entry: ActivityEntry }) {
  return (
    <li className={styles.activityRow}>
      <span className={styles.activityIcon} data-tone={entry.tone} aria-hidden="true">
        {entry.tone === "green" ? (
          <Check />
        ) : entry.tone === "amber" ? (
          <AlertTriangle />
        ) : entry.tone === "red" ? (
          <AlertCircle />
        ) : (
          <i />
        )}
      </span>
      <span className={styles.activityText}>
        <span title={entry.text}>{activityLine(entry)}</span>
        {entry.workspace && <span className={styles.activitySub}>{entry.workspace}</span>}
      </span>
      {entryTime(entry)}
    </li>
  );
}

/** One reconnect, folded into one line. Open it to see each step. */
function ActivityGroupRow({ item }: { item: Extract<ActivityFeedItem, { kind: "reconnect" }> }) {
  const steps = item.steps.length;
  return (
    <li className={styles.activityGroup}>
      <details>
        <summary className={styles.activitySummary}>
          <span className={styles.activityIcon} data-tone={item.ongoing ? "amber" : "muted"} aria-hidden="true">
            <Refresh />
          </span>
          <span className={styles.activityText}>
            <span>{item.summary}</span>
            <span className={styles.activitySub}>
              {[item.workspace, `${steps} ${steps === 1 ? "step" : "steps"}`].filter(Boolean).join(" · ")}
            </span>
          </span>
          {entryTime(item)}
          <span className={styles.activityChevron} aria-hidden="true">
            <ChevronDown />
          </span>
        </summary>
        <ol className={styles.activitySteps}>
          {item.steps.map((step, index) => (
            <li key={`${step.at}-${index}`}>
              <span title={step.text}>{activityLine(step)}</span>
              {entryTime(step, true)}
            </li>
          ))}
        </ol>
      </details>
    </li>
  );
}

function ActivityCard({ state, preview, now }: { state: DaemonState; preview?: boolean; now: number }) {
  const [expanded, setExpanded] = useState(false);
  const grouped = Array.isArray(state.activity_feed);
  const entries: ActivityFeedItem[] = grouped
    ? (state.activity_feed as ActivityFeedItem[])
    : state.activity.map((entry) => ({ ...entry, kind: "event" as const }));
  const shown = expanded ? entries : entries.slice(0, ACTIVITY_SHORT);
  const dated = shown.map((entry) => ({ entry, at: activityDate(entry) }));
  // Day headings only when the list spans more than today.
  const days = new Set(dated.map(({ at }) => (at ? dayHeading(at, now) : "")));
  const withDays = days.size > 1 || (days.size === 1 && !days.has("Today"));
  const rows: ReactNode[] = [];
  let lastDay = "";
  dated.forEach(({ entry, at }, index) => {
    const day = at ? dayHeading(at, now) : "";
    if (withDays && day && day !== lastDay) {
      lastDay = day;
      rows.push(
        <li key={`day-${day}-${index}`} className={styles.activityDay}>
          {day}
        </li>,
      );
    }
    const key = `${entry.kind}-${entry.workspace}-${entry.at || `${entry.date}-${entry.time}`}-${index}`;
    rows.push(
      entry.kind === "reconnect" ? <ActivityGroupRow key={key} item={entry} /> : <ActivityEventRow key={key} entry={entry} />,
    );
  });

  const description = preview
    ? "Sample events, newest first."
    : grouped
      ? "Newest first. Each reconnect is one line: open it to see the steps."
      : "What Stillgreen did lately, newest first.";

  return (
    <Card plain aria-labelledby="activity-title">
      <CardHeader titleId="activity-title" title="Activity" description={description} />
      {state.activity_today && <TodaySummary today={state.activity_today} />}
      {entries.length === 0 ? (
        <CardBody>
          <p className={styles.muted}>
            Nothing yet. Events show up here when Stillgreen connects to Slack or checks your status.
          </p>
        </CardBody>
      ) : (
        <CardBody flush>
          <ol className={styles.activity}>{rows}</ol>
        </CardBody>
      )}
      {entries.length > ACTIVITY_SHORT && (
        <CardFooter>
          <span>
            Showing {shown.length} of {entries.length}
          </span>
          <Button size="sm" variant="ghost" aria-expanded={expanded} onClick={() => setExpanded((value) => !value)}>
            {expanded ? "Show less" : "Show all"}
          </Button>
        </CardFooter>
      )}
    </Card>
  );
}

// ------------------------------------------------------------------ connection

function ConnectionCard({
  state,
  preview,
  unreachable,
  lastOkAt,
  now,
  host,
  accessCode,
  daemonUrl,
}: {
  state: DaemonState;
  preview?: boolean;
  unreachable: boolean;
  lastOkAt: number | null;
  now: number;
  host: string;
  accessCode: string;
  daemonUrl: string;
}) {
  const [reveal, setReveal] = useState(false);
  const { toast } = useToast();
  const masked = maskCode(accessCode);

  async function copy() {
    if (await copyText(accessCode)) {
      toast({ tone: "success", title: "Access code copied" });
    } else {
      toast({ tone: "danger", title: "Couldn't copy", description: "Select the code and copy it by hand." });
    }
  }

  const badge = preview ? (
    <Badge>Not connected</Badge>
  ) : unreachable ? (
    <Badge tone="warning" dot>
      Can&apos;t reach
    </Badge>
  ) : (
    <Badge tone="info" dot>
      Connected
    </Badge>
  );

  return (
    <Card plain aria-labelledby="connection-title">
      <CardHeader
        titleId="connection-title"
        title="Connection"
        description={preview ? "Connect to control your own Stillgreen." : "This browser talks straight to your Stillgreen."}
        actions={badge}
      />
      <CardBody className={styles.connBody}>
        <dl className={styles.facts}>
          <div>
            <dt>Address</dt>
            <dd className="mono">{host}</dd>
          </div>
          <div>
            <dt>Version</dt>
            <dd>
              <span className="mono">{state.version}</span>
              {state.daemon.update_pending && (
                <span className={styles.factNote}>Updated files are waiting. Run ./sg-local restart to finish the update.</span>
              )}
            </dd>
          </div>
          <div>
            <dt>Running for</dt>
            <dd>{state.daemon.running ? since(state.daemon.started_at, now) || "Just started" : "Not running"}</dd>
          </div>
          <div>
            <dt>Last update</dt>
            <dd>{lastOkAt ? ago(lastOkAt, now) : "Sample"}</dd>
          </div>
          {state.autostart && (
            <div>
              <dt>Start at login</dt>
              <dd>
                {state.autostart.supported ? (state.autostart.enabled ? "On" : "Off") : "Not built in here"}
                <span className={styles.factNote}>
                  {state.autostart.note}
                  {state.autostart.command && (
                    <>
                      {" "}
                      <code className="mono">{state.autostart.command}</code>
                    </>
                  )}
                </span>
              </dd>
            </div>
          )}
        </dl>
        {!preview && accessCode && (
          <div className={styles.codeWrap}>
            <span className={styles.groupLabel}>Access code</span>
            <div className={styles.codeBox}>
              <span className={cx("mono", styles.codeText)}>
                {reveal ? accessCode : masked}
                {!reveal && <span className="visually-hidden"> (partly hidden)</span>}
              </span>
              <IconButton size="sm" label={reveal ? "Hide access code" : "Show access code"} onClick={() => setReveal((v) => !v)}>
                {reveal ? <EyeOff /> : <Eye />}
              </IconButton>
              <IconButton size="sm" label="Copy access code" onClick={() => void copy()}>
                <Copy />
              </IconButton>
            </div>
          </div>
        )}
        <p className={styles.privacy}>
          <Lock aria-hidden="true" />
          <span>Your Slack login stays on your Stillgreen. It never goes to this website.</span>
        </p>
      </CardBody>
      <CardFooter>
        {preview ? (
          <span>Free, and runs on your own computer or server.</span>
        ) : (
          <>
            <span>Change the code on your control page.</span>
            <Button size="sm" variant="ghost" href={daemonUrl} target="_blank" rel="noreferrer" iconRight={<ArrowUpRight />}>
              Open control page
            </Button>
          </>
        )}
      </CardFooter>
    </Card>
  );
}

// ------------------------------------------------------------------ add workspace

function AddWorkspaceDialog({
  open,
  onClose,
  preview,
  daemonUrl,
  onConnect,
}: {
  open: boolean;
  onClose: () => void;
  preview?: boolean;
  daemonUrl: string;
  onConnect?: () => void;
}) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      size="lg"
      icon={<Puzzle />}
      title="Add a Slack workspace"
      description="The quickest way is the Stillgreen extension for Chrome. It reads your Slack login in your browser and sends it straight to your Stillgreen."
      actions={
        <>
          <Button onClick={onClose}>Close</Button>
          {preview ? (
            <Button
              variant="primary"
              onClick={() => {
                onClose();
                onConnect?.();
              }}
            >
              Connect Stillgreen
            </Button>
          ) : (
            <Button variant="primary" href={`${daemonUrl}/#add`} target="_blank" rel="noreferrer" iconRight={<ArrowUpRight />}>
              Open control page
            </Button>
          )}
        </>
      }
    >
      <ol className={styles.steps}>
        <li>
          <span className={styles.stepNum} aria-hidden="true">1</span>
          <span>Open Slack in Chrome and sign in to the workspace.</span>
        </li>
        <li>
          <span className={styles.stepNum} aria-hidden="true">2</span>
          <span>
            Click the Stillgreen extension, then <strong>Capture from Slack</strong>.
          </span>
        </li>
        <li>
          <span className={styles.stepNum} aria-hidden="true">3</span>
          <span>The workspace shows up here in a few seconds.</span>
        </li>
      </ol>
      <p className={styles.dialogNote}>
        {preview
          ? "Connect your Stillgreen first. "
          : "No extension? You can also paste the two Slack values on your control page. "}
        <Link href="/setup#add-slack" className={styles.inlineLink}>
          Read the setup guide
        </Link>
      </p>
    </Dialog>
  );
}

// ------------------------------------------------------------------ the view

export function DashboardView({
  state,
  api,
  onState,
  preview,
  unreachable = false,
  lastOkAt,
  daemonUrl,
  host,
  accessCode,
  notices = [],
  onDisconnect,
  onConnect,
}: ViewProps) {
  const { toast } = useToast();
  const [busy, setBusy] = useState("");
  const [adding, setAdding] = useState(false);
  const [disconnecting, setDisconnecting] = useState(false);
  const [diagnostics, setDiagnostics] = useState<Omit<DiagnosticsView, "run" | "download">>({
    result: null,
    error: null,
    running: false,
    downloading: false,
  });
  const now = useNow();
  const zone = useMemo(() => browserTimezone(), []);

  async function runDiagnostics() {
    setDiagnostics((current) => ({ ...current, running: true, error: null }));
    try {
      const result = await api.diagnostics();
      setDiagnostics((current) => ({ ...current, result, error: null, running: false }));
    } catch (caught) {
      setDiagnostics((current) => ({ ...current, error: errorInfo(caught), running: false }));
    }
  }

  async function downloadReport() {
    setDiagnostics((current) => ({ ...current, downloading: true }));
    try {
      const { blob, filename } = await api.report();
      saveBlob(blob, filename);
      toast({
        tone: "success",
        title: "Report saved",
        description: `${filename} is in your downloads. It has no passwords, tokens or access code.`,
      });
    } catch (caught) {
      const info = errorInfo(caught);
      toast({ tone: "danger", title: info.title, description: [info.message, info.action].filter(Boolean).join(" "), duration: 10000 });
    } finally {
      setDiagnostics((current) => ({ ...current, downloading: false }));
    }
  }

  const diagnosticsView: DiagnosticsView = {
    ...diagnostics,
    run: () => void runDiagnostics(),
    download: () => void downloadReport(),
  };
  const steps = setupSteps(state, { unreachable, diagnostics: diagnostics.result });
  const showChecklist = !preview && needsSetupHelp(steps);

  function stepAction(action: "check" | "add" | "schedule") {
    if (action === "add") {
      setAdding(true);
      return;
    }
    const target = document.getElementById(action === "check" ? "check-setup" : "schedule-title");
    target?.scrollIntoView({ behavior: "smooth", block: "start" });
    if (action === "check") void runDiagnostics();
  }

  const run: Runner = async (key, call, success) => {
    setBusy(key);
    try {
      const next = await call();
      onState(next);
      const message = success(next);
      toast({
        tone: "success",
        title: message.title,
        description: preview ? `${message.description ? `${message.description} ` : ""}Sample only, nothing was sent.` : message.description,
      });
      return next;
    } catch (caught) {
      const info = errorInfo(caught);
      toast({
        tone: "danger",
        title: info.code === "unknown" ? "That didn't work" : info.title,
        description: [info.message, info.action].filter(Boolean).join(" "),
        duration: 10000,
      });
      return null;
    } finally {
      setBusy("");
    }
  };

  const shared = { state, busy, run, api };

  return (
    <>
      <TopBar
        host={host}
        version={state.version}
        preview={preview}
        unreachable={unreachable}
        mood={brandMood(state, unreachable, now)}
        onDisconnect={() => setDisconnecting(true)}
        onConnect={onConnect}
      />
      <main id="main" className={styles.main}>
        <div className={cx("container", styles.page)}>
          {notices.length > 0 && (
            <div className={styles.notices}>
              {notices.map((notice, index) => (
                <Banner key={index} tone={notice.tone} title={notice.title} actions={notice.actions}>
                  {notice.body}
                </Banner>
              ))}
            </div>
          )}

          <div className={styles.pageHeader}>
            <div>
              <h1 className={styles.pageTitle}>Overview</h1>
              <p className={styles.pageSubtitle}>
                {preview ? (
                  "Sample data. Connect your Stillgreen to see your own."
                ) : (
                  <>
                    {longDate(now)}
                    {zone && <> · Times shown in {zone}</>}
                  </>
                )}
              </p>
            </div>
            <Button size="sm" icon={<Plus />} onClick={() => setAdding(true)}>
              Add workspace
            </Button>
          </div>

          {showChecklist && <SetupChecklist steps={steps} onAction={stepAction} />}

          <StatusCard {...shared} unreachable={unreachable} lastOkAt={lastOkAt} now={now} preview={preview} />

          <div className={styles.grid}>
            <div className={styles.col}>
              <NeedsYouCard state={state} />
              <ActivityCard state={state} preview={preview} now={now} />
              <WorkspacesCard {...shared} unreachable={unreachable} onAdd={() => setAdding(true)} />
              <ScheduleCard {...shared} />
            </div>
            <div className={styles.col}>
              <KeepOnlineCard {...shared} now={now} />
              <ConnectionCard
                state={state}
                preview={preview}
                unreachable={unreachable}
                lastOkAt={lastOkAt}
                now={now}
                host={host}
                accessCode={accessCode}
                daemonUrl={daemonUrl}
              />
              <DiagnosticsCard view={diagnosticsView} preview={preview} />
            </div>
          </div>

          <HonestyNote className={styles.honesty} />

          <footer className={styles.footer}>
            <span>
              Stillgreen{state.version && !preview ? <span className="mono"> v{state.version}</span> : null} is free and open
              source. Not made by or connected to Slack.
            </span>
            <span className={styles.footerLinks}>
              <Link href="/setup">Setup guide</Link>
              <Link href="/privacy">Privacy</Link>
              <a href={GITHUB_URL} target="_blank" rel="noreferrer">
                GitHub
              </a>
            </span>
          </footer>
        </div>
      </main>

      <AddWorkspaceDialog
        open={adding}
        onClose={() => setAdding(false)}
        preview={preview}
        daemonUrl={daemonUrl}
        onConnect={onConnect}
      />
      <ConfirmDialog
        open={disconnecting}
        title="Disconnect this browser?"
        description="This browser forgets your Stillgreen address and access code. Stillgreen keeps running on your computer or server."
        confirmLabel="Disconnect"
        icon={<Signal />}
        onConfirm={() => {
          setDisconnecting(false);
          onDisconnect?.();
        }}
        onCancel={() => setDisconnecting(false)}
      />
    </>
  );
}

function SkeletonCard({ lines = 3 }: { lines?: number }) {
  return (
    <Card plain as="div" aria-hidden="true">
      <div className={styles.skeletonHead}>
        <Skeleton width="32%" height={14} />
        <Skeleton width="58%" height={12} />
      </div>
      <div className={styles.skeletonBody}>
        {Array.from({ length: lines }, (_, index) => (
          <Skeleton key={index} width={`${88 - index * 14}%`} height={12} />
        ))}
      </div>
    </Card>
  );
}

/**
 * The first paint, before the browser takes over. The real view depends on
 * the browser's clock, locale and saved daemon, so the server never renders it.
 */
export function DashboardSkeleton({ message = "Loading the dashboard…" }: { message?: string }) {
  return (
    <>
      <header className={styles.topbar}>
        <div className={cx("container", styles.topbarInner)}>
          <Brand size="sm" mood="off" />
          <span className={styles.crumbSep} aria-hidden="true">
            /
          </span>
          <span className={styles.crumb}>Dashboard</span>
        </div>
      </header>
      <main id="main" className={styles.main} aria-busy="true">
        <div className={cx("container", styles.page)}>
          <div className={styles.pageHeader}>
            <div>
              <h1 className={styles.pageTitle}>Overview</h1>
              <p className={styles.pageSubtitle} role="status">
                {message}
              </p>
            </div>
          </div>
          <SkeletonCard lines={2} />
          <div className={styles.grid}>
            <div className={styles.col}>
              <SkeletonCard />
              <SkeletonCard lines={4} />
            </div>
            <div className={styles.col}>
              <SkeletonCard lines={5} />
            </div>
          </div>
        </div>
      </main>
    </>
  );
}

/** Inline code for banners. */
export function Code({ children }: { children: ReactNode }) {
  return <code className={styles.code}>{children}</code>;
}
