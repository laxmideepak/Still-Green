import Link from "next/link";
import type { ReactNode } from "react";
import { ArrowRight } from "../icons";
import docs from "./docs.module.css";

/** A "where to go next" card at the end of a docs page. */
export function NextLink({ href, kicker, title, children }: { href: string; kicker: string; title: string; children: ReactNode }) {
  return (
    <Link href={href} className={docs.nextLink}>
      <span className={docs.nextKicker}>{kicker}</span>
      <span className={docs.nextTitle}>
        {title}
        <ArrowRight aria-hidden="true" />
      </span>
      <span className={docs.nextText}>{children}</span>
    </Link>
  );
}
