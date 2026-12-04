// Shared by the worker (background.js, via importScripts) and the popup
// (popup.js, via a <script> tag). The worker is the trust boundary: it runs
// these same checks before it sends the Slack session anywhere.

const DEFAULT_DAEMON = "http://127.0.0.1:8765";
// Bump when the consent notice in popup.html changes; everyone is asked again.
const CONSENT_VERSION = 1;
const LOOPBACK_HOSTS = new Set(["127.0.0.1", "localhost", "[::1]"]);

function isLoopback(url) {
  try {
    return LOOPBACK_HOSTS.has(new URL(url).hostname);
  } catch {
    return false;
  }
}

// Plain http is allowed only to this machine; any other host must use https,
// and credentials in the URL are refused.
function daemonUrlProblem(value) {
  let url;
  try {
    url = new URL(value);
  } catch {
    return "The Stillgreen address is not a valid web address.";
  }
  if (url.username || url.password) {
    return "The Stillgreen address must not contain a username or password.";
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    return "The Stillgreen address must start with http:// or https://.";
  }
  if (url.protocol === "https:") return null;
  if (url.protocol === "http:" && LOOPBACK_HOSTS.has(url.hostname)) return null;
  return "Refusing to send your Slack session over plain http to another machine. Use http://127.0.0.1:8765 or an https:// URL.";
}

// Codes pasted from chat or docs often carry smart dashes, spaces or lowercase.
function normalizeCode(value) {
  return String(value || "")
    .replace(/[‐-―−]/g, "-")
    .replace(/\s+/g, "")
    .toUpperCase();
}

function hostOf(url) {
  try {
    return new URL(url).host;
  } catch {
    return url;
  }
}

function originOf(url) {
  try {
    return new URL(url).origin;
  } catch {
    return "";
  }
}

// Consent is for one notice version and one destination: the notice names
// the Stillgreen address the login goes to, so a new address needs a new OK.
function consentFits(consent, origin) {
  return Boolean(consent && consent.version === CONSENT_VERSION && origin && consent.origin === origin);
}
