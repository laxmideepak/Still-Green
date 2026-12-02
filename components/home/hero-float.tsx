import { BrandMark } from "@/components/brand";
import { CheckCircle } from "@/components/icons";
import styles from "./hero-float.module.css";

// Sample data for the picture only.
const rows: { name: string; on: [number, number]; gap?: number }[] = [
  { name: "Larchmere", on: [8, 100], gap: 62 },
  { name: "Fernway", on: [20, 74] },
  { name: "Design Club", on: [32, 88], gap: 48 },
];

/**
 * The hero picture: the dashboard taken apart into cards that float at
 * different depths. Each card arrives once on load; the "back to green"
 * card slides in again a few times, and again whenever the pointer is over
 * the stage. Inert and hidden from screen readers; the label speaks for it.
 */
export function HeroFloat() {
  return (
    <figure className={styles.stage} aria-label="Stillgreen showing you as active in Slack, 99.9% of today, with short gaps fixed">
      <div className={styles.glow} aria-hidden="true" />

      <div className={`${styles.card} ${styles.status}`} inert>
        <BrandMark className={styles.mark} />
        <span className={styles.statusText}>
          <strong>You&apos;re green</strong>
          <span>Slack confirmed · until 5:00 PM</span>
        </span>
        <span className={styles.live} aria-hidden="true">
          <i />
          Live
        </span>
      </div>

      <div className={`${styles.card} ${styles.ring}`} inert>
        <svg viewBox="0 0 80 80" aria-hidden="true">
          <circle cx="40" cy="40" r="34" className={styles.ringTrack} />
          <circle cx="40" cy="40" r="34" className={styles.ringFill} pathLength={100} />
        </svg>
        <span className={styles.ringText}>
          <strong>99.9%</strong>
          <span>active today</span>
        </span>
      </div>

      <div className={`${styles.card} ${styles.bars}`} inert>
        <span className={styles.barsHead}>Today</span>
        {rows.map((row) => (
          <span key={row.name} className={styles.barRow}>
            <span className={styles.barName}>{row.name}</span>
            <span className={styles.track}>
              <span className={styles.fill} style={{ left: `${row.on[0]}%`, width: `${row.on[1] - row.on[0]}%` }} />
              {row.gap !== undefined && <span className={styles.gap} style={{ left: `${row.gap}%` }} />}
            </span>
          </span>
        ))}
      </div>

      <div className={`${styles.card} ${styles.toast}`} inert>
        <span className={styles.toastIcon}>
          <CheckCircle />
        </span>
        <span className={styles.toastText}>
          <strong>Back to green</strong>
          <span>Away for 41 s in Larchmere, fixed</span>
        </span>
      </div>
    </figure>
  );
}
