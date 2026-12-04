/** Shared links and names for the website. Safe in server and client code. */
/** Where the website lives. Used for share previews, robots.txt and the sitemap. */
export const SITE_URL = "https://stillgreen.vercel.app";
/** Where Stillgreen serves its control page on your own computer. */
export const LOCAL_URL = "http://127.0.0.1:8765";
export const GITHUB_URL = "https://github.com/laxmideepak/Still-Green";
export const README_URL = `${GITHUB_URL}#readme`;
export const ISSUES_URL = `${GITHUB_URL}/issues`;
export const EXTENSION_ZIP_URL = `${GITHUB_URL}/releases/latest/download/stillgreen-extension.zip`;
export const CLOUD_GUIDE_URL = `${GITHUB_URL}/blob/main/docs/cloud.md`;
/** Mac app waitlist: a GitHub issue people 👍 or subscribe to. Swap for a form link later. */
export const MAC_WAITLIST_URL = `${GITHUB_URL}/issues/28`;
/** Homebrew install (this repository is its own tap; see Formula/stillgreen.rb). */
export const BREW_TAP = `brew tap laxmideepak/stillgreen ${GITHUB_URL}`;
export const BREW_INSTALL = "brew install stillgreen";
/** Newer Homebrew requires this once before installing from a tap outside Homebrew. */
export const BREW_TRUST = "brew trust laxmideepak/stillgreen";
/** One-line install (public/install): downloads, sets up, starts and opens the control page. */
export const CURL_INSTALL = `curl -fsSL ${SITE_URL}/install | sh`;
