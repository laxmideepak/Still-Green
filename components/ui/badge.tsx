import type { HTMLAttributes, ReactNode } from "react";
import { cx } from "./cx";
import styles from "./badge.module.css";

export type BadgeTone = "success" | "neutral" | "warning";

export type BadgeProps = HTMLAttributes<HTMLSpanElement> & {
  /** success = active/online, warning = paused, neutral = everything else. */
  tone?: BadgeTone;
  children: ReactNode;
};

/**
 *   <Badge tone="success">Active</Badge>
 */
export function Badge({ tone = "neutral", className, children, ...rest }: BadgeProps) {
  return (
    <span className={cx(styles.badge, tone !== "neutral" && styles[tone], className)} {...rest}>
      <span className={styles.dot} aria-hidden="true" />
      {children}
    </span>
  );
}
