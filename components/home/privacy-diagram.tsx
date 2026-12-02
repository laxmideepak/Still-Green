import { BrandMark } from "@/components/brand";
import { Lock, X } from "@/components/icons";
import styles from "./home-visuals.module.css";

/**
 * Where your Slack login travels: browser to Stillgreen on your computer,
 * and Stillgreen to Slack. Pulses run along the two links; the missing
 * middle server is shown struck out. Pulses rest under reduced motion.
 */
export function PrivacyDiagram() {
  return (
    <figure
      className={styles.flow}
      aria-label="Your browser talks to Stillgreen on your computer, and only Stillgreen talks to Slack. There is no Stillgreen server."
    >
      <div className={styles.flowRow} aria-hidden="true">
        <div className={styles.node}>
          <img src="/icons/chrome.svg" alt="" width={32} height={32} />
          <strong>Your browser</strong>
          <span>Your control page</span>
        </div>
        <span className={styles.link}>
          <i />
        </span>
        <div className={`${styles.node} ${styles.nodeHub}`}>
          <BrandMark className={styles.hubMark} />
          <strong>Stillgreen</strong>
          <span>
            <Lock /> On your computer
          </span>
        </div>
        <span className={styles.link}>
          <i />
        </span>
        <div className={styles.node}>
          <img src="/icons/slack.svg" alt="" width={32} height={32} />
          <strong>Slack</strong>
          <span>slack.com</span>
        </div>
      </div>
      <div className={styles.noServer} aria-hidden="true">
        <X />
        <span>No Stillgreen server in the middle</span>
      </div>
    </figure>
  );
}
