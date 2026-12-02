import Link from "next/link";
import Script from "next/script";
import type { ReactNode } from "react";
import { CopyPromptButton } from "@/components/copy-prompt";
import { DayMoment } from "@/components/home/day-moment";
import { HeroFloat } from "@/components/home/hero-float";
import { PrivacyDiagram } from "@/components/home/privacy-diagram";
import { ProductPreview } from "@/components/home/product-preview";
import { TypedCommand } from "@/components/home/typed-command";
import { WeekSchedule } from "@/components/home/week-schedule";
import { ArrowRight, Calendar, ChevronDown, ChevronRight, Github, Lock, Shield } from "@/components/icons";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";
import { Badge, type BadgeTone, Button } from "@/components/ui";
import { BREW_INSTALL, GITHUB_URL, ISSUES_URL, MAC_WAITLIST_URL } from "@/lib/site";
import styles from "./page.module.css";

// Each control shows the status label the dashboard itself uses for it.
const controls: { chip: string; tone: BadgeTone; title: string; body: string }[] = [
  { chip: "9 AM – 5 PM", tone: "success", title: "Your hours", body: "Weekdays 9 to 5, late nights, any schedule." },
  { chip: "Until 7 PM", tone: "success", title: "Keep me online", body: "For an hour or two, or until a time tonight." },
  { chip: "Paused", tone: "warning", title: "Pause anytime", body: "Everything, or one workspace at a time." },
  { chip: "Away (set by you)", tone: "neutral", title: "Respects your away", body: "If you set yourself away, it stays that way." },
];

const privacy: { icon: ReactNode; title: string }[] = [
  { icon: <Lock />, title: "Saved only on your computer" },
  { icon: <Shield />, title: "Locked with your own access code" },
  { icon: <Github />, title: "Open source, no account, no tracking" },
];

const faqs: { q: string; a: ReactNode }[] = [
  {
    q: "Is it really free?",
    a: "Yes. No account and no paid plan. It runs on your own computer.",
  },
  {
    q: "Does my laptop need to stay on?",
    a: (
      <>
        Yes, Stillgreen stops when your computer sleeps. If you need it always on, you can{" "}
        <Link href="/setup#cloud">run it on a small cloud server</Link> instead.
      </>
    ),
  },
  {
    q: "Will I always show as active?",
    a: "Not always. Slack decides your final status, and this isn't an official Slack feature, so it may stop working if Slack changes.",
  },
  {
    q: "Can this website see my Slack login?",
    a: "No. The dashboard runs in your browser and talks straight to Stillgreen on your computer. Your login only ever goes to Slack.",
  },
  {
    q: "Is it OK to use at work?",
    a: "It depends on where you work. Keeping your status active automatically may be against your employer's rules or Slack's terms. Check first.",
  },
];

export default function HomePage() {
  return (
    <>
      <SiteHeader />
      <main id="main">
        <section className={styles.hero} aria-labelledby="hero-title">
          <div className={`container ${styles.heroGrid}`}>
            <div className={styles.enter}>
              <a href={MAC_WAITLIST_URL} className={styles.announce} target="_blank" rel="noreferrer">
                <span className={styles.announcePill}>Soon</span>
                <span>A Mac app. Join the waitlist</span>
                <ChevronRight />
              </a>
              <h1 className={styles.h1} id="hero-title" data-moment="liquid-type" data-moment-opts='{"strength": 0.9}'>
                Help keep Slack <span className={styles.green}>green</span>,
                <br /> on your schedule.
              </h1>
              <p className={styles.lead}>
                Show as active in Slack during the hours you choose. Free and open source, and it runs on your own
                computer, so your Slack login stays with you.
              </p>
              <div className={styles.ctas}>
                <Button href="/setup" variant="primary" size="lg" iconRight={<ArrowRight />}>
                  Set it up
                </Button>
                <CopyPromptButton />
              </div>
              <p className={styles.note}>
                Slack decides your final status. This isn&apos;t an official Slack feature, and your workplace may
                not allow it.
              </p>
            </div>
            <div className={styles.heroVisual}>
              <HeroFloat />
            </div>
          </div>
        </section>

        <section className={`${styles.section} ${styles.clipX}`} aria-labelledby="dash-title">
          <div className="container">
            <h2 className={`${styles.h2} ${styles.center}`} id="dash-title">
              Every workspace on one dashboard.
            </h2>
            <p className={`${styles.lead} ${styles.center}`}>
              See who you show as active, pause one workspace, and watch each short gap get fixed. It runs in your
              browser and talks only to Stillgreen on your computer.
            </p>
            <div className={styles.dashWrap}>
              <ProductPreview bare />
            </div>
          </div>
        </section>

        <section className={styles.section} aria-labelledby="hours-title">
          <div className={`container ${styles.split}`}>
            <div>
              <h2 className={styles.h2} id="hours-title">
                Your hours, set once for the whole week.
              </h2>
              <ul className={styles.controls}>
                {controls.map((item) => (
                  <li key={item.title}>
                    <span className={styles.controlHead}>
                      <span className={styles.h3}>{item.title}</span>
                      <Badge tone={item.tone} dot aria-hidden="true">
                        {item.chip}
                      </Badge>
                    </span>
                    <span className={styles.body}>{item.body}</span>
                  </li>
                ))}
              </ul>
            </div>
            <WeekSchedule />
          </div>
        </section>

        <section className={styles.section} aria-labelledby="day-title">
          <div className="container">
            <h2 className={styles.h2} id="day-title">
              See how your day went.
            </h2>
            <p className={styles.lead}>
              How much of today you showed as active, and each short gap Stillgreen fixed on its own. If Slack signs
              you out, a card says what to do.
            </p>
            <div className={styles.dayWrap}>
              <DayMoment />
            </div>
          </div>
        </section>

        <section className={`${styles.section} ${styles.band}`} aria-labelledby="privacy-title">
          <div className={`container ${styles.narrowWide}`}>
            <h2 className={styles.h2} id="privacy-title">
              Your Slack login never leaves your computer.
            </h2>
            <p className={styles.lead}>
              Your browser talks to Stillgreen on your computer, and only Stillgreen talks to Slack.{" "}
              <Link href="/privacy">Read the privacy policy</Link>.
            </p>
            <div className={styles.diagramWrap}>
              <PrivacyDiagram />
            </div>
            <ul className={styles.points}>
              {privacy.map((point) => (
                <li key={point.title}>
                  {point.icon}
                  {point.title}
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section id="how" className={styles.section} aria-labelledby="how-title">
          <div className="container">
            <h2 className={styles.h2} id="how-title">
              Three steps. About five minutes.
            </h2>
            <ol className={styles.steps}>
              <li>
                <span className={styles.stepIcons} aria-hidden="true">
                  <img src="/icons/homebrew.svg" alt="" width={21} height={32} />
                </span>
                <span className={styles.stepNumber}>Step 1</span>
                <h3 className={styles.h3}>Install it</h3>
                <p className={styles.body}>One Homebrew command on a Mac, or let an AI assistant do it for you.</p>
                <TypedCommand command={BREW_INSTALL} className={styles.term} />
              </li>
              <li>
                <span className={styles.stepIcons} aria-hidden="true">
                  <img src="/icons/chrome.svg" alt="" width={32} height={32} />
                  <img src="/icons/brave.svg" alt="" width={27} height={32} />
                  <img src="/icons/microsoft-edge.svg" alt="" width={32} height={32} />
                  <img src="/icons/slack.svg" alt="" width={32} height={32} />
                </span>
                <span className={styles.stepNumber}>Step 2</span>
                <h3 className={styles.h3}>Add your Slack</h3>
                <p className={styles.body}>
                  Sign in to Slack in Chrome, Brave or Edge and click Capture in the extension. Your login goes to your
                  own computer.
                </p>
              </li>
              <li>
                <span className={`${styles.stepIcons} ${styles.stepGlyph}`} aria-hidden="true">
                  <Calendar />
                </span>
                <span className={styles.stepNumber}>Step 3</span>
                <h3 className={styles.h3}>Pick your hours</h3>
                <p className={styles.body}>Choose the days and times you want to show as active. Stillgreen does the rest.</p>
              </li>
            </ol>
          </div>
        </section>

        <section className={styles.section} aria-labelledby="faq-title">
          <div className={`container ${styles.faqGrid}`}>
            <div>
              <h2 className={styles.h2} id="faq-title">
                Questions about Stillgreen
              </h2>
              <p className={styles.lead}>
                Something else?{" "}
                <a href={ISSUES_URL} target="_blank" rel="noreferrer">
                  Ask on GitHub
                </a>
                .
              </p>
            </div>
            <div className={styles.faq}>
              {faqs.map((item) => (
                <details key={item.q} className={styles.faqItem}>
                  <summary>
                    {item.q}
                    <ChevronDown />
                  </summary>
                  <p>{item.a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section
          className={styles.scene}
          data-big-scene="dot-becomes-the-full-stop"
          data-big-scene-opts='{"cut": true}'
          style={{ ["--h" as string]: 1 }}
          aria-labelledby="claim-title"
        >
          <div className="sc__stage">
            <h2 className="dfs__line" id="claim-title">
              Your status, always green.
            </h2>
            <p className="dfs__sub">Set it up once and let it run all week, on your own computer.</p>
          </div>
        </section>

        <section className={styles.final} aria-labelledby="final-title">
          <div className="container">
            <h2 className={styles.finalTitle} id="final-title">
              Ready in about five minutes.
            </h2>
            <div className={styles.ctas}>
              <Button href="/setup" variant="primary" size="lg" iconRight={<ArrowRight />}>
                Set it up
              </Button>
              <CopyPromptButton />
            </div>
            <p className={styles.note}>
              Rather have a Mac app?{" "}
              <a href={MAC_WAITLIST_URL} target="_blank" rel="noreferrer">
                Join the waitlist
              </a>
              . Prefer the code? <a href={GITHUB_URL}>It&apos;s on GitHub</a>.
            </p>
          </div>
        </section>
      </main>
      <SiteFooter />
      {/* The taste skill's kit, served as plain files from public/assets. */}
      <Script src="/assets/scenes/scenes.js" type="module" strategy="afterInteractive" />
      <Script src="/assets/moments/moments.js" type="module" strategy="afterInteractive" />
    </>
  );
}
