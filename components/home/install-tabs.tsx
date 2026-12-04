"use client";

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { copyText } from "../ui";
import { AI_SETUP_PROMPT } from "@/lib/ai-setup";
import { BREW_INSTALL, BREW_TAP, BREW_TRUST, CURL_INSTALL, GITHUB_URL } from "@/lib/site";
import styles from "./install-tabs.module.css";

type Tab = { id: string; label: string; lines: string[]; copy?: string; hint: string };

const START = "sg-local web --daemon --open";

const TABS: Tab[] = [
  {
    id: "curl",
    label: "curl",
    lines: [CURL_INSTALL],
    hint: "Mac or Linux. Sets everything up and opens your control page. No sudo, no account.",
  },
  {
    id: "brew",
    label: "brew",
    lines: [BREW_TAP, BREW_TRUST, BREW_INSTALL, START],
    hint: "Mac with Homebrew. If brew says trust is unknown, that's fine.",
  },
  {
    id: "git",
    label: "git",
    lines: [`git clone ${GITHUB_URL}.git`, "cd Still-Green", `./${START}`],
    hint: "Needs git and Python 3.9 or newer. Everything stays in the folder.",
  },
  {
    id: "ai",
    label: "ai",
    lines: ["# a setup prompt for Claude, ChatGPT, Cursor or Copilot"],
    copy: AI_SETUP_PROMPT,
    hint: "Paste it into your assistant. It walks you through each step. Never paste Slack tokens into a chat.",
  },
];

/**
 * The install command, one tab per way to install, with a Copy button that
 * says Copied. Arrow keys move between tabs.
 */
export function InstallTabs() {
  const [active, setActive] = useState(0);
  const [copied, setCopied] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const tab = TABS[active];

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const select = (i: number) => {
    setActive(i);
    setCopied(false);
  };

  const onKey = (e: KeyboardEvent) => {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = (active + step + TABS.length) % TABS.length;
    select(next);
    tabRefs.current[next]?.focus();
  };

  const onCopy = async () => {
    if (await copyText(tab.copy ?? tab.lines.join("\n"))) {
      setCopied(true);
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => setCopied(false), 1600);
    }
  };

  return (
    <div className={styles.root}>
      <div className={styles.tabs} role="tablist" aria-label="How to install" onKeyDown={onKey}>
        {TABS.map((t, i) => (
          <button
            key={t.id}
            ref={(el) => {
              tabRefs.current[i] = el;
            }}
            type="button"
            role="tab"
            id={`install-tab-${t.id}`}
            aria-selected={i === active}
            aria-controls="install-panel"
            tabIndex={i === active ? 0 : -1}
            className={styles.tab}
            onClick={() => select(i)}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div id="install-panel" role="tabpanel" aria-labelledby={`install-tab-${tab.id}`} className={styles.panel}>
        <pre className={styles.code} key={tab.id}>
          {tab.lines.map((line) => (
            <code key={line} className={line.startsWith("#") ? styles.comment : undefined}>
              {!line.startsWith("#") && (
                <span className={styles.prompt} aria-hidden="true">
                  ${" "}
                </span>
              )}
              {line}
            </code>
          ))}
        </pre>
        <button type="button" className={styles.copy} data-copied={copied || undefined} onClick={onCopy}>
          {copied ? "Copied" : tab.copy ? "Copy prompt" : "Copy"}
        </button>
      </div>
      <p className={styles.hint}>{tab.hint}</p>
      <span className="visually-hidden" aria-live="polite">
        {copied ? "Copied to clipboard" : ""}
      </span>
    </div>
  );
}
