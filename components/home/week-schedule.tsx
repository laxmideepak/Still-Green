import { Clock } from "@/components/icons";
import styles from "./home-visuals.module.css";

// Sample week for the picture only: weekdays 9 to 5, a late Thursday.
const days: { day: string; from: number; to: number }[] = [
  { day: "Mon", from: 9, to: 17 },
  { day: "Tue", from: 9, to: 17 },
  { day: "Wed", from: 9, to: 17 },
  { day: "Thu", from: 9, to: 19 },
  { day: "Fri", from: 9, to: 17 },
  { day: "Sat", from: 0, to: 0 },
  { day: "Sun", from: 0, to: 0 },
];

const START = 6; // the grid shows 6 AM to 10 PM
const HOURS = 16;
const pct = (hour: number) => `${((hour - START) / HOURS) * 100}%`;

/** A still picture of the schedule editor. Inert; the figure label speaks for it. */
export function WeekSchedule() {
  return (
    <figure className={styles.window} aria-label="A weekly schedule: weekdays 9 AM to 5 PM, Thursday until 7 PM">
      <div className={styles.windowBody} inert>
        <div className={styles.schedHead}>
          <strong>Your hours</strong>
          <span className={styles.mono}>Weekdays · 9:00 AM – 5:00 PM</span>
        </div>
        <div className={styles.week}>
          {days.map((d) => (
            <div key={d.day} className={styles.weekRow}>
              <span className={styles.weekDay}>{d.day}</span>
              <span className={styles.weekTrack}>
                {d.to > d.from && (
                  <span className={styles.weekOn} style={{ left: pct(d.from), width: `calc(${pct(d.to)} - ${pct(d.from)})` }} />
                )}
              </span>
            </div>
          ))}
          <div className={styles.weekTicks}>
            {[6, 9, 12, 15, 18, 21].map((h) => (
              <span key={h} style={{ left: pct(h) }}>
                {h === 12 ? "12 PM" : h < 12 ? `${h} AM` : `${h - 12} PM`}
              </span>
            ))}
          </div>
        </div>
        <div className={styles.keep}>
          <Clock />
          <span>
            Keep me online until <strong>7:00 PM</strong>
          </span>
          <span className={styles.keepOn} aria-hidden="true" />
        </div>
      </div>
    </figure>
  );
}
