import type { Metadata } from "next";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";
import { Button } from "@/components/ui";
import { LOCAL_URL } from "@/lib/site";
import styles from "../not-found.module.css";

export const metadata: Metadata = {
  title: "Dashboard",
  description: "Your Stillgreen dashboard is the control page on your own computer or server.",
};

// The hosted dashboard is gone: Stillgreen's own control page has the same
// controls. This page stays so old links (and older extensions) still help.
export default function DashboardPage() {
  return (
    <>
      <SiteHeader />
      <main id="main" className={styles.main}>
        <div className="container">
          <div className={styles.inner}>
            <h1 className={styles.title}>Your dashboard runs on your own Stillgreen</h1>
            <p className={styles.text}>
              Open <code>{LOCAL_URL}</code> on the computer where Stillgreen runs (or run{" "}
              <code>./sg-local web --open</code>). On a cloud server, open your server&apos;s own{" "}
              <code>https://</code> address. Sign in with your access code.
            </p>
            <div className={styles.actions}>
              <Button href={LOCAL_URL} variant="primary">
                Open {LOCAL_URL.replace("http://", "")}
              </Button>
              <Button href="/setup">Setup guide</Button>
            </div>
          </div>
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
