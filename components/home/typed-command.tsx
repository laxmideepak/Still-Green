"use client";

import { useEffect, useRef, useState } from "react";

/**
 * A command that types itself out once when it comes into view, and again
 * when the pointer moves over it. The whole command is in the page for
 * screen readers and copy-paste; under reduced motion it is simply shown.
 */
export function TypedCommand({ command, className }: { command: string; className?: string }) {
  const ref = useRef<HTMLElement>(null);
  const [shown, setShown] = useState(command.length);
  const [run, setRun] = useState(0);

  useEffect(() => {
    const el = ref.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setRun((n) => n + 1);
          io.disconnect();
        }
      },
      { threshold: 1 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    if (run === 0) return;
    setShown(0);
    let i = 0;
    const timer = setInterval(() => {
      i += 1;
      setShown(i);
      if (i >= command.length) clearInterval(timer);
    }, 45);
    return () => clearInterval(timer);
  }, [run, command]);

  const typing = shown < command.length;
  return (
    <code
      ref={ref}
      className={className}
      aria-label={command}
      onPointerEnter={() => {
        if (!typing && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) setRun((n) => n + 1);
      }}
    >
      <span aria-hidden="true">$ </span>
      <span aria-hidden="true">{command.slice(0, shown)}</span>
      <span aria-hidden="true" style={{ visibility: "hidden" }}>
        {command.slice(shown)}
      </span>
    </code>
  );
}
