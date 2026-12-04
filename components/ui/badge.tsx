import type { HTMLAttributes, ReactNode } from "react";
import { cx } from "./cx";
import styles from "./badge.module.css";

export type BadgeTone = "success" | "neutral" | "warning";

export type BadgeProps = HTMLAttributes<HTMLSpanElement> & {
  /** success = active/online, warning = paused, neutral = everything else. */
  tone?: BadgeTone;
  /** Shows a small status dot before the label. */
  dot?: boolean;
  children: ReactNode;
};

/**
 *   <Badge tone="success" dot>Active</Badge>
 */
export function Badge({ tone = "neutral", dot, className, children, ...rest }: BadgeProps) {
  return (
    <span className={cx(styles.badge, tone !== "neutral" && styles[tone], className)} {...rest}>
      {dot && <span className={styles.dot} aria-hidden="true" />}
      {children}
    </span>
  );
}
