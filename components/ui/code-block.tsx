"use client";

import { useEffect, useRef, useState } from "react";
import { Check, Copy } from "../icons";
import { IconButton } from "./button";
import { cx } from "./cx";
import styles from "./code-block.module.css";

type CodeBlockProps = {
  /** The text to show and copy. Lines are kept as written. */
  code: string;
  /** A prompt shown before single-line commands, e.g. "$". Not copied. */
  prompt?: string;
  /** Accessible name of the copy button. */
  copyLabel?: string;
  /** Hide the copy button. */
  noCopy?: boolean;
  className?: string;
};

/** [copied, copy(text), setCopied]: copied stays true for `ms` after a successful copy. */
export function useCopied(ms = 1600) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const copy = (text: string) =>
    navigator.clipboard.writeText(text).then(
      () => {
        setCopied(true);
        window.clearTimeout(timer.current);
        timer.current = window.setTimeout(() => setCopied(false), ms);
      },
      () => {},
    );
  return [copied, copy, setCopied] as const;
}

/** A small copy icon button that says Copied, with a polite live message. */
export function CopyButton({
  text,
  label,
  className,
  copiedClassName,
}: {
  text: string;
  label: string;
  className?: string;
  copiedClassName?: string;
}) {
  const [copied, copy] = useCopied();
  return (
    <>
      <IconButton
        label={copied ? "Copied" : label}
        size="sm"
        className={cx(className, copied && copiedClassName)}
        onClick={() => copy(text)}
      >
        {copied ? <Check /> : <Copy />}
      </IconButton>
      <span className="visually-hidden" aria-live="polite">
        {copied ? "Copied to clipboard" : ""}
      </span>
    </>
  );
}

/** "Copy the AI setup prompt" -> "Code: the AI setup prompt", so each scrolling box has its own name. */
function codeName(copyLabel: string) {
  const what = copyLabel.replace(/^Copy:?\s*/i, "").trim();
  return what ? `Code: ${what}` : "Code";
}

/**
 * A command or snippet in the mono font (Geist Mono) with a copy button.
 *
 *   <CodeBlock prompt="$" code="sg-local start" copyLabel="Copy start command" />
 */
export function CodeBlock({ code, prompt, copyLabel = "Copy", noCopy, className }: CodeBlockProps) {
  const preRef = useRef<HTMLPreElement>(null);
  const [scrolls, setScrolls] = useState(false);
  const multiline = code.includes("\n");

  // A box whose text scrolls must be reachable with the keyboard (Safari does
  // not do this on its own). Boxes that fit stay out of the Tab order.
  useEffect(() => {
    const el = preRef.current;
    if (!el) return;
    const check = () =>
      setScrolls(el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1);
    check();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(check);
    observer.observe(el);
    return () => observer.disconnect();
  }, [code]);

  return (
    <div className={cx(styles.block, multiline && styles.multiline, className)}>
      {prompt && !multiline && (
        <span className={styles.prompt} aria-hidden="true">
          {prompt}
        </span>
      )}
      <pre
        ref={preRef}
        className={styles.code}
        tabIndex={scrolls ? 0 : undefined}
        role={scrolls ? "region" : undefined}
        aria-label={scrolls ? codeName(copyLabel) : undefined}
      >
        <code>{code}</code>
      </pre>
      {!noCopy && (
        <CopyButton text={code} label={copyLabel} className={styles.copy} copiedClassName={styles.copied} />
      )}
    </div>
  );
}
