# Publishing the extension on the Chrome Web Store

Everything the store asks for, ready to paste. The upload itself has to be
done by the person who owns the developer account.

## 1. Build the zip

```bash
cd extension && rm -f ../dist/stillgreen-extension.zip && zip -qrX ../dist/stillgreen-extension.zip . -x README.md -x ".*"
```

`dist/` is ignored by git. Bump `"version"` in `extension/manifest.json` before
every new upload; the store refuses a version it has already seen.

## 2. Upload

1. Sign in at <https://chrome.google.com/webstore/devconsole> with the Google
   account that will own the listing. The first time, Google asks for a
   one-time US$5 registration fee and a verified contact email.
2. Click **New item** and choose `dist/stillgreen-extension.zip`.
3. Fill in the tabs below, then click **Submit for review**.

## 3. Store listing tab

**Name** (from the manifest): Stillgreen

**Summary** (from the manifest, 132 characters max):
Sends your signed-in Slack session only to your own Stillgreen (normally on this computer), so Slack can show you as active.

**Description:**

```text
Stillgreen is a free, open source app that keeps a Slack connection open from
your own computer, so Slack can show you as active while you work.

This extension is the easy way to add your Slack to Stillgreen:

1. Start Stillgreen on your computer (see the setup guide).
2. Sign in to Slack in Chrome.
3. Click the Stillgreen icon, paste your access code and click
   "Capture from Slack".

The extension reads your Slack session only when you click that button, shows
you what it will do first, and sends it only to the Stillgreen address you
set (normally http://127.0.0.1:8765 on this computer, or your own https://
server). It never sends anything to us or to anyone else. There are no
analytics, ads or trackers.

You need the Stillgreen app running for this extension to do anything.
Setup guide: https://stillgreen.vercel.app/setup
Source code: https://github.com/laxmideepak/Still-Green

Only use Stillgreen on Slack workspaces where you are allowed to. Your
employer's rules may not allow it.
```

**Category:** Productivity (Tools also fits).

**Language:** English.

**Graphics** (all in this folder):

| Field | File |
| --- | --- |
| Store icon (128×128) | `extension/icons/icon128.png` |
| Screenshots (1280×800) | `screenshot-1-popup.jpg`, `screenshot-2-control-page.jpg`, `screenshot-3-activity.jpg` |
| Small promo tile (440×280) | `promo-small-440x280.jpg` |

**Website:** https://stillgreen.vercel.app
**Support:** https://github.com/laxmideepak/Still-Green/issues

## 4. Privacy tab

**Single purpose:**
Add the user's own signed-in Slack session to the Stillgreen app they run
themselves, so Stillgreen can keep them shown as active in Slack.

**Permission justifications:**

| Permission | Why |
| --- | --- |
| `cookies` | Reads Slack's `d` session cookie for slack.com, only when the user clicks "Capture from Slack". Stillgreen needs it, with the token, to connect to Slack as the user. |
| `scripting` | Runs a small function in the user's open app.slack.com tab to read the workspace list and session token Slack keeps in that tab's local storage. Only on click. |
| `storage` | Remembers the Stillgreen address, the access code and that the user accepted the notice, in this browser only. |
| Host `https://*.slack.com/*` | Needed to read the cookie and run the function above on the user's own Slack tabs. |
| Host `http://127.0.0.1/*`, `http://localhost/*` | Sends the captured session to the Stillgreen app on this computer and checks whether it is running. |

**Remote code:** No, I am not using remote code. All code is in the package.

**Data usage**, tick:
- Authentication information (the Slack session token and cookie).
- Website content is **not** collected.

Then tick all three statements:
- I do not sell or transfer user data to third parties, outside of the approved use cases.
- I do not use or transfer user data for purposes that are unrelated to my item's single purpose.
- I do not use or transfer user data to determine creditworthiness or for lending purposes.

**Privacy policy URL:** https://stillgreen.vercel.app/privacy

## 5. Distribution tab

Visibility **Public**, or **Unlisted** to start: an unlisted item can only be
found by its link, which suits a tool people install from the setup guide.

## Before you submit: review risk

Google reviews extensions that read login cookies closely. Expect a slower,
manual review, and possibly questions or a rejection. These help:

- The listing, permission notes and privacy policy all say the same thing:
  the session goes only to the user's own Stillgreen, only on click.
- The code is small, readable and not minified; reviewers can check it.
- Keep the name and text free of words like "token grabber" or "bypass".

Slack's own terms also apply to anyone who uses Stillgreen; the store may ask
about that too.
