"use client";

import type { ReactNode } from "react";
import { CopyButton } from "../ui";
import styles from "../start-guide.module.css";

export type CommandRow = {
  /** The full command. Upper-case words like NAME are placeholders. */
  command: string;
  description: ReactNode;
};

/** Show placeholders such as NAME in a quieter style (the capture group puts them at odd indices). */
const renderCommand = (command: string) =>
  command.split(/\b([A-Z][A-Z_]{2,})\b/).map((part, i) =>
    i % 2 ? (
      <span key={i} className={styles.placeholder}>
        {part}
      </span>
    ) : (
      part
    ),
  );

/** A card-style table of commands, each with a copy button. */
export function CommandTable({ rows, caption }: { rows: CommandRow[]; caption: string }) {
  return (
    <div className={styles.tableWrap}>
      <table className={styles.table}>
        <caption className="visually-hidden">{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Command</th>
            <th scope="col">What it does</th>
            <th scope="col">
              <span className="visually-hidden">Copy</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.command}>
              <td className={styles.command}>
                <code>{renderCommand(row.command)}</code>
              </td>
              <td className={styles.description}>{row.description}</td>
              <td className={styles.copyCell}>
                <CopyButton
                  text={row.command}
                  label={`Copy: ${row.command}`}
                  className={styles.copy}
                  copiedClassName={styles.copied}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
