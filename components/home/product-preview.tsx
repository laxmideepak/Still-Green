import { Badge, Button } from "@/components/ui";
import { CheckCircle, Lock, Pause, Refresh } from "@/components/icons";
import styles from "./product-preview.module.css";

type Workspace = {
  initial: string;
  name: string;
  host: string;
  tone: "info" | "warning" | "neutral";
  status: { label: string; tone: "success" | "warning" | "neutral" };
};

// Example workspaces for the picture only. Not real people or data.
const workspaces: Workspace[] = [
  { initial: "L", name: "Larchmere", host: "larchmere.slack.com", tone: "info", status: { label: "Active", tone: "success" } },
  { initial: "F", name: "Fernway", host: "fernway.slack.com", tone: "warning", status: { label: "Paused", tone: "warning" } },
  { initial: "D", name: "Design Club", host: "designclub.slack.com", tone: "neutral", status: { label: "Away (set by you)", tone: "neutral" } },
];

const ticks = ["12 AM", "6 AM", "12 PM", "6 PM", "now"];

type Segment = { from: number; to: number; state: "active" | "gap" };

// Today's bars, in percent of the day so far. Gaps are a few seconds long,
// drawn as thin marks; the empty part is off (paused, or set away by you).
const bars: { name: string; segments: Segment[] }[] = [
  {
    name: "Larchmere",
    segments: [
      { from: 0, to: 6, state: "active" },
      { from: 36, to: 100, state: "active" },
      { from: 52, to: 52.6, state: "gap" },
      { from: 88, to: 88.6, state: "gap" },
    ],
  },
  { name: "Fernway", segments: [{ from: 36, to: 71, state: "active" }] },
  {
    name: "Design Club",
    segments: [
      { from: 36, to: 62, state: "active" },
      { from: 47, to: 47.6, state: "gap" },
    ],
  },
];

/**
 * A small, still picture of the dashboard, built from the real UI parts.
 * It is inert: not focusable and hidden from screen readers, which get the
 * figure's label instead.
 */
export function ProductPreview({ bare = false }: { bare?: boolean }) {
  return (
    <figure className={styles.figure} aria-label="Preview of the Stillgreen dashboard, with sample data">
      <div className={styles.frame} inert>
        {!bare && (
        <div className={styles.chrome}>
          <span className={styles.dots}>
            <i />
            <i />
            <i />
          </span>
          <span className={styles.url}>
            <Lock />
            stillgreen.vercel.app/dashboard
          </span>
          <span className={styles.chromeSpacer} />
        </div>
        )}

        <div className={styles.body}>
          <div className={`${styles.panel} ${styles.status}`}>
            <span className={styles.pulse}>
              <i />
            </span>
            <span className={styles.statusText}>
              <strong>Active</strong>
              <span>Slack confirmed · until 5:00 PM</span>
            </span>
            <Button size="sm" icon={<Pause />}>
              Pause
            </Button>
          </div>

          <div className={`${styles.panel} ${styles.timeline}`}>
            <div className={styles.timelineHead}>
              <span>
                <strong className={styles.big}>99.9%</strong> shown as active today
              </span>
              <span className={styles.timelineDay}>Activity</span>
            </div>
            <p className={styles.timelineSub}>3 short gaps, each fixed by Stillgreen on its own.</p>
            <div className={styles.bars}>
              {bars.map((bar) => (
                <div key={bar.name} className={styles.barRow}>
                  <span className={styles.barName}>{bar.name}</span>
                  <span className={styles.track}>
                    {bar.segments.map((seg, index) => (
                      <span
                        key={index}
                        className={styles.seg}
                        data-state={seg.state}
                        style={{ left: `${seg.from}%`, width: `${seg.to - seg.from}%` }}
                      />
                    ))}
                  </span>
                </div>
              ))}
            </div>
            <div className={styles.ticks}>
              {ticks.map((tick, index) => (
                <span key={index}>{tick}</span>
              ))}
            </div>
            <div className={styles.event}>
              <span className={styles.eventIcon}>
                <Refresh />
              </span>
              <span className={styles.eventText}>
                <span>Away for 41 s, then fixed</span>
                <span className={styles.eventSub}>Larchmere · 5 steps</span>
              </span>
              <span className={styles.mono}>2:14 PM</span>
            </div>
          </div>

          <ul className={`${styles.panel} ${styles.list}`}>
            {workspaces.map((ws) => (
              <li key={ws.name} className={styles.row}>
                <span className={`${styles.avatar} ${styles[ws.tone]}`}>{ws.initial}</span>
                <span className={styles.wsText}>
                  <span className={styles.wsName}>{ws.name}</span>
                  <span className={styles.wsHost}>{ws.host}</span>
                </span>
                <Badge tone={ws.status.tone} dot>
                  {ws.status.label}
                </Badge>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {!bare && (
      <div className={styles.toast} inert>
        <span className={styles.toastIcon}>
          <CheckCircle />
        </span>
        <span className={styles.toastText}>
          <strong>Schedule started</strong>
          <span>Slack confirmed you as active in Larchmere</span>
        </span>
      </div>
      )}
    </figure>
  );
}
