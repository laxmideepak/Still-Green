"use client";

import { useEffect, useRef, useState } from "react";
import styles from "./home-visuals.module.css";

// Sample week for the picture only: weekdays 9 to 5, and Thursday kept
// online until 7 with "Keep me online".
const days: { day: string; from?: number; to?: number; extra?: number }[] = [
  { day: "Mon", from: 9, to: 17 },
  { day: "Tue", from: 9, to: 17 },
  { day: "Wed", from: 9, to: 17 },
  { day: "Thu", from: 9, to: 17, extra: 19 },
  { day: "Fri", from: 9, to: 17 },
  { day: "Sat" },
  { day: "Sun" },
];

const START = 6; // the scale runs 6 AM to 10 PM
const HOURS = 16;
const pct = (hour: number) => ((hour - START) / HOURS) * 100;

/**
 * The week as open pills on the page, no window around them. When it comes
 * into view each day's bar grows from 9 AM, one after another, and
 * Thursday's "Keep me online" stretch follows. Plays once; under reduced
 * motion the finished week shows straight away.
 */
export function WeekSchedule() {
  const ref = useRef<HTMLElement>(null);
  const [play, setPlay] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setPlay(true);
          io.disconnect();
        }
      },
      { threshold: 0.4 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <figure
      ref={ref}
      className={styles.weekFig}
      data-play={play || undefined}
      aria-label="A weekly schedule: weekdays 9 AM to 5 PM, Thursday kept online until 7 PM, weekends off"
    >
      <div className={styles.week} aria-hidden="true">
        {days.map((d, i) => (
          <div key={d.day} className={styles.weekRow} style={{ ["--i" as string]: i }}>
            <span className={styles.weekDay}>{d.day}</span>
            <span className={styles.weekTrack}>
              {d.from !== undefined && d.to !== undefined ? (
                <>
                  <span className={styles.weekOn} style={{ left: `${pct(d.from)}%`, width: `${pct(d.to) - pct(d.from)}%` }} />
                  {d.extra !== undefined && (
                    <span
                      className={styles.weekExtra}
                      style={{ left: `${pct(d.to)}%`, width: `${pct(d.extra) - pct(d.to)}%` }}
                    >
                      <em>+2 h</em>
                    </span>
                  )}
                </>
              ) : (
                <span className={styles.weekOff}>Off</span>
              )}
            </span>
          </div>
        ))}
        <div className={styles.weekTicks}>
          {[6, 9, 12, 15, 18, 21].map((h) => (
            <span key={h} style={{ left: `${pct(h)}%` }}>
              {h === 12 ? "12 PM" : h < 12 ? `${h} AM` : `${h - 12} PM`}
            </span>
          ))}
        </div>
      </div>
    </figure>
  );
}
