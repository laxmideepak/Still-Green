"use client";

import { useEffect, useRef, useState } from "react";
import styles from "./home-visuals.module.css";

// Sample day for the picture: three short gaps, each fixed on its own.
const gaps = [
  { at: 24, label: "10:55 AM · 41 s" },
  { at: 58, label: "1:38 PM · 12 s" },
  { at: 83, label: "3:38 PM · 20 s" },
];

/**
 * The page's one moment: when the section comes into view, a workday fills
 * green from 9 to 5 and each short gap shows up, then closes. Plays once.
 * Under reduced motion it shows the finished day straight away.
 */
export function DayMoment() {
  const ref = useRef<HTMLDivElement>(null);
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
      { threshold: 0.5 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <figure
      ref={ref}
      className={styles.day}
      data-play={play || undefined}
      aria-label="A workday from 9 AM to 5 PM shown as active, with three short gaps that Stillgreen fixed"
    >
      <div className={styles.dayHead} aria-hidden="true">
        <span className={styles.dayStat}>99.9%</span>
        <span>shown as active, 9 AM to 5 PM</span>
      </div>
      <div className={styles.dayTrack} aria-hidden="true">
        <span className={styles.dayFill} />
        {gaps.map((gap, index) => (
          <span
            key={gap.at}
            className={styles.dayGap}
            style={{ left: `${gap.at}%`, ["--i" as string]: index }}
          >
            <em>{gap.label} · fixed</em>
          </span>
        ))}
      </div>
      <div className={styles.dayTicks} aria-hidden="true">
        <span>9 AM</span>
        <span>11 AM</span>
        <span>1 PM</span>
        <span>3 PM</span>
        <span>5 PM</span>
      </div>
    </figure>
  );
}
