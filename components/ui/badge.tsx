import type { HTMLAttributes, ReactNode } from "react";
import { cx } from "./cx";
import styles from "./badge.module.css";

export type BadgeTone = "success" | "neutral" | "warning";

type BadgeProps = Omit<HTMLAttributes<HTMLSpanElement>, "className"> & {
  /** success = active/online, warning = paused, neutral = everything else. */
  tone?: BadgeTone;
  children: ReactNode;
};

/**
 *   <Badge tone="success">Active</Badge>
 */
export function Badge({ tone = "neutral", children, ...rest }: BadgeProps) {
  return (
    <span className={cx(styles.badge, tone !== "neutral" && styles[tone])} {...rest}>
      <span className={styles.dot} aria-hidden="true" />
      {children}
    </span>
  );
}
