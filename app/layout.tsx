import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { ToastProvider } from "@/components/ui/toast";
import { SITE_URL } from "@/lib/site";
import "./globals.css";

// The token --font-sans reads --font-geist, and --font-mono reads --font-geist-mono.
const sans = Geist({
  subsets: ["latin"],
  variable: "--font-geist",
  display: "swap",
});

const mono = Geist_Mono({
  subsets: ["latin"],
  variable: "--font-geist-mono",
  display: "swap",
});

const title = "Stillgreen — help keep your Slack status active on your schedule";
const description =
  "Stillgreen keeps a Slack connection open like the Slack web app during the hours you choose, which helps keep you active. Slack decides your final status. It is free and runs on your own computer. Your tokens never go to this website.";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: {
    default: title,
    template: "%s — Stillgreen",
  },
  description,
  applicationName: "Stillgreen",
  keywords: ["Slack status", "Slack presence", "stay active on Slack", "self-hosted", "open source"],
  openGraph: {
    title,
    description,
    type: "website",
    siteName: "Stillgreen",
    url: "/",
  },
  twitter: {
    card: "summary_large_image",
    title,
    description,
  },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#0a0a0b" },
  ],
  colorScheme: "light dark",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable}`} suppressHydrationWarning>
      <body>
        <a className="skip-link" href="#main">
          Skip to content
        </a>
        <ToastProvider>{children}</ToastProvider>
      </body>
    </html>
  );
}
