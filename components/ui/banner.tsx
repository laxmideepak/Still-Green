import type { ReactNode } from "react";
import { AlertTriangle } from "../icons";
import styles from "./banner.module.css";

type BannerProps = {
  title?: ReactNode;
  /** The message. */
  children?: ReactNode;
};

/**
 * An inline warning about the page or a section.
 *
 *   <Banner title="Treat these like a password">Anyone with them can act as you.</Banner>
 */
export function Banner({ title, children }: BannerProps) {
  return (
    <div className={styles.banner} role="status">
      <span className={styles.icon} aria-hidden="true">
        <AlertTriangle />
      </span>
      <div className={styles.text}>
        {title && <p className={styles.title}>{title}</p>}
        {children && <div className={styles.description}>{children}</div>}
      </div>
    </div>
  );
}
