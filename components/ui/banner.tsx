import type { ReactNode } from "react";
import { AlertTriangle, Info } from "../icons";
import { cx } from "./cx";
import styles from "./banner.module.css";

export type BannerTone = "neutral" | "warning";

export type BannerProps = {
  tone?: BannerTone;
  title?: ReactNode;
  /** The message. */
  children?: ReactNode;
  className?: string;
};

/**
 * An inline message about the page or a section.
 *
 *   <Banner tone="warning" title="Treat these like a password">Anyone with them can act as you.</Banner>
 */
export function Banner({ tone = "neutral", title, children, className }: BannerProps) {
  return (
    <div className={cx(styles.banner, tone === "warning" && styles.warning, className)} role="status">
      <span className={styles.icon} aria-hidden="true">
        {tone === "warning" ? <AlertTriangle /> : <Info />}
      </span>
      <div className={styles.text}>
        {title && <p className={styles.title}>{title}</p>}
        {children && <div className={styles.description}>{children}</div>}
      </div>
    </div>
  );
}
