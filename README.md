<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/banner-dark.svg">
    <img src="docs/banner-light.svg" alt="Stillgreen helps keep your Slack status green on your schedule. A sample status pill, labeled Sample, reads: Active, until 5:00 PM." width="100%">
  </picture>
</p>

<p align="center">
  <strong>Helps keep your Slack status green, on your schedule.<br>Free, open source, and it runs on your own computer.</strong>
</p>

<p align="center">
  <a href="https://github.com/laxmideepak/Still-Green/actions/workflows/tests.yml"><img src="https://github.com/laxmideepak/Still-Green/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-15803d" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white" alt="Python 3.9+">
</p>

<p align="center">
  <a href="https://stillgreen.vercel.app"><strong>Website</strong></a> ·
  <a href="https://stillgreen.vercel.app/dashboard"><strong>Dashboard</strong></a> ·
  <a href="#quick-start-5-minutes"><strong>Quick start</strong></a> ·
  <a href="#troubleshooting"><strong>Troubleshooting</strong></a> ·
  <a href="#privacy-and-security"><strong>Privacy</strong></a>
</p>

<p align="center">
  <img src="docs/demo.gif" alt="The Stillgreen dashboard: the user picks Keep me online for 2 hours, pauses one workspace, then opens a reconnect in the Activity card to see its steps." width="860">
</p>

## What it does

Slack marks you away when you step out for a few minutes or your laptop sleeps.
Stillgreen keeps a Slack connection open from your own computer, like the Slack
web app does, which helps Slack keep showing you as active.

- **Always on, or on a schedule.** Pick the days, hours and timezone.
- **Keep me online** for 30 min to 3 h, or until a time today. **Pause** any time, for everything or one workspace.
- **Many workspaces**, added with one click in the Chrome extension.
- **Respects your "away".** If you set yourself away in Slack, Stillgreen leaves it alone.
- **Honest status.** "Stillgreen running", "Slack login valid" and "Presence confirmed" are shown separately. Presence is confirmed only when Slack itself says you are active.
- **Activity at a glance.** How much of today Slack showed you as active, a bar for the day, and each reconnect as one line you can open.
- **Needs you.** A red card appears only when something needs you, for example when Slack signs a workspace out, and says what to do.
- **Private.** Your Slack login stays on your computer and is only sent to Slack.

<details>
<summary><strong>Screenshots</strong> (sample data)</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/dashboard-dark.png">
  <img src="docs/screenshots/dashboard-light.png" alt="The dashboard: active in 2 of 3 workspaces, Keep me online until 5:00 PM, and the Activity card with today's bars and one line per reconnect." width="100%">
</picture>

| Control page on your computer | On a phone | Chrome extension |
| --- | --- | --- |
| <img src="docs/screenshots/server-page.png" alt="The control page, with one reconnect opened to show its steps." width="420"> | <img src="docs/screenshots/mobile.png" alt="The Activity card on a phone." width="200"> | <img src="docs/screenshots/extension.png" alt="The extension after adding a workspace." width="200"> |

</details>

> [!IMPORTANT]
> Slack decides your final status. Slack's official API cannot force a person to be active, so Stillgreen uses your web session. It may stop working if Slack changes, Slack does not officially support it, and your employer may not allow it. Use it only where you are allowed to.

## Quick start (5 minutes)

**You need:** macOS or Linux, Python 3.9 or newer (a Mac's built-in `python3` works), `git`, and Chrome, Edge or Brave. No `pip` or `sudo`. On a new Mac, the first `git` or `python3` may ask to install the developer tools: click **Install**.

**1. Download and start Stillgreen**

```bash
git clone https://github.com/laxmideepak/Still-Green.git
cd Still-Green
./sg-local web --daemon --open
```

The first run sets itself up in about a minute: it makes a private `.venv` folder and installs the locked packages from `requirements.lock`. Nothing is installed outside the `Still-Green` folder. Then Stillgreen starts in the background and opens its control page at <http://127.0.0.1:8765>. You can close the terminal.

The control page shows your **access code** (`SG-XXXX-XXXX-XXXX`). Lost it? Run `./sg-local web --show-code`.

<details>
<summary><strong>On a Mac with Homebrew?</strong></summary>

<br>

```bash
brew tap laxmideepak/stillgreen https://github.com/laxmideepak/Still-Green
brew trust laxmideepak/stillgreen
brew install stillgreen
sg-local web --daemon --open
```

Then use `sg-local` wherever this guide says `./sg-local`. If `brew trust` is an unknown command, skip it. Homebrew prints where the extension folder is. To start at every login: `brew services start stillgreen`. Rather have a Mac app? [Join the waitlist](https://github.com/laxmideepak/Still-Green/issues/28).

</details>

**2. Add Slack with the Chrome extension**

1. Open `chrome://extensions` and turn on **Developer mode** (top right).
2. Click **Load unpacked** and choose the `extension` folder inside `Still-Green`.
3. Click the Stillgreen icon in the toolbar. Leave the address as `http://127.0.0.1:8765` and paste your **access code**.
4. Sign in at <https://app.slack.com> in the same Chrome window.
5. Click **Capture from Slack**. The first time, it explains what it reads and where it goes. Read it and click **I understand, continue**.

The workspace appears on the control page within seconds. About a minute later, **Presence confirmed** turns green.

<details>
<summary><strong>Prefer not to use the extension?</strong></summary>

<br>

Run `./sg-local add` in your own terminal and paste two values when it asks (the input is hidden):

1. Open <https://app.slack.com> in Chrome and sign in. Open DevTools and go to the **Network** tab. Reload.
2. **Token:** filter for `api`, click a request such as `client.boot`, open **Payload** and copy `token` (starts with `xoxc-`).
3. **Cookie:** in **Application → Cookies → https://app.slack.com**, copy the cookie named `d` (starts with `xoxd-`).

Treat both like a password. More in [extension/README.md](extension/README.md).

</details>

**3. (Optional) Use the online dashboard**

Open <https://stillgreen.vercel.app/dashboard>, click **Connect Stillgreen**, and enter `http://127.0.0.1:8765` and your access code. It has the same controls as the control page.

> [!NOTE]
> Stillgreen stops when your computer sleeps or shuts down. To start it at every login on macOS, run `./sg-local install-launchd`. To keep it running with the laptop closed, see [Run it in the cloud](#run-it-in-the-cloud-advanced).

## Set up with an AI assistant

Copy this prompt into **Claude Code**, **Cursor**, **Codex**, **ChatGPT** or **Claude**. Coding assistants can run the commands for you; chat apps give you one command at a time. You still add Slack yourself with the extension.

````text
Help me set up Stillgreen (https://github.com/laxmideepak/Still-Green) on this computer. It is open source and runs only on my computer.

If you can run terminal commands, run the steps yourself and tell me in one line what each command does first. If you cannot, give me one command at a time, wait for me to paste the output, then tell me the next step. Use plain, simple words.

Steps:
1. Check that this is macOS or Linux, that git works, and that "python3 --version" is 3.9 or newer.
2. git clone https://github.com/laxmideepak/Still-Green.git && cd Still-Green
3. ./sg-local web --daemon --open  (the first run sets itself up in about a minute)
4. ./sg-local doctor  (explain anything that is not OK, and how to fix it)
5. Walk me through adding Slack with the Stillgreen Chrome extension: open chrome://extensions, turn on Developer mode, click Load unpacked and choose the "extension" folder inside Still-Green, paste the access code shown on the control page at http://127.0.0.1:8765, sign in at https://app.slack.com, then click Capture from Slack. I do this part myself.
6. ./sg-local doctor --check-tokens  (confirm everything is OK)

Rules:
- Never ask me for my Slack token (xoxc-...), my Slack "d" cookie (xoxd-...) or my access code, and never ask me to paste them into this chat. If I paste one by mistake, tell me to sign out of Slack's other sessions so it stops working.
- Do not use sudo, do not install anything outside the Still-Green folder, and never turn off certificate (TLS) checks.
- If something fails, read the error message (and .venv-setup.log if setup failed) and explain it before you try something else.
- If the repository has an AGENTS.md file, follow it.
````

> [!WARNING]
> Never paste your Slack token (`xoxc-...`), the `d` cookie (`xoxd-...`) or your access code into any AI chat.

## Everyday use

Everything works from the dashboard, the control page, or the terminal. Run `./sg-local --help` for all commands.

| I want to… | Dashboard / control page | Terminal |
| --- | --- | --- |
| See if it is working | The status at the top | `./sg-local status` |
| Only run during work hours | **Schedule** → **Scheduled** → **Save schedule** | `./sg-local schedule set --days mon-fri --start 09:00 --end 17:00` |
| Run all the time | **Schedule** → **Always on** | `./sg-local schedule always` |
| Run only when I turn it on | **Schedule** → **Only when I ask**, then **Keep me online** for 1 h or until 5 PM. When the time ends, Stillgreen turns off and Slack shows your real status. | `./sg-local schedule manual`, then `./sg-local stay 1h` |
| Keep helping for a while, even off schedule | **Keep me online** | `./sg-local stay 90m` or `./sg-local stay --until 17:00` |
| Stop for a while | **Pause 1 h** / **Pause until I resume** | `./sg-local pause --for 2h` |
| Stop one workspace | **Pause** on that workspace | `./sg-local pause --workspace NAME` |
| Start again | **Resume** | `./sg-local resume` |
| Remove a workspace and its login | **Remove** | `./sg-local remove NAME` |
| See what happened | **Activity** | `./sg-local logs -f` |
| Start, stop, restart | | `./sg-local start` / `stop` / `restart` |

**Reading the Activity card:** the big number is how much of today Slack showed you as active. On the bar, green is active, a small yellow mark is a short gap that Stillgreen fixed, and grey is off, paused or asleep. Below it, each reconnect is one line, such as "Away for 41 s, then fixed": open it to see each step.

## Troubleshooting

Click **Check my setup** on the dashboard or control page, or run `./sg-local doctor --check-tokens`. Each line says what is wrong and what to do. Asking for help? Attach `./sg-local doctor --report stillgreen-report.txt` (it leaves out tokens, cookies and your access code).

| What you see | What to do |
| --- | --- |
| **Needs you: Slack signed you out here** | Sign in at app.slack.com and click **Capture from Slack** again. |
| Setup says it **could not install** what it needs | Check you are online and run `./sg-local` again. Details are in `.venv-setup.log`. |
| **Python is too old** | Install Python 3.9 or newer from <https://www.python.org/downloads/>. |
| **An update is waiting** | Run `./sg-local restart`. |
| **Connected · waiting for Slack to confirm** for more than a few minutes | Slack may not be counting the connection. Slack decides your final status. |
| **Security certificate not trusted** | Your company network may use its own certificate. Use Python 3.10 or newer (it trusts your computer's certificates), then delete the `.venv` folder and run `./sg-local` again. Or ask IT to install the company certificate, or point `SSL_CERT_FILE` at it. Never turn off security checks. |
| Dashboard **could not reach** Stillgreen | Run `./sg-local start` and check the address is `http://127.0.0.1:8765`. |
| Dashboard says the **origin is not allowed** | Use <https://stillgreen.vercel.app/dashboard>. |
| **Access code not accepted** | Copy it again with `./sg-local web --show-code`. After 10 wrong tries, wait a minute. |
| **Away (set by you)** | You set yourself away in Slack. Stillgreen leaves it alone. |
| Extension says **No Slack token found** | Reload app.slack.com while signed in, then try again. |

## Update and uninstall

**Update:** in the `Still-Green` folder, run `git pull && ./sg-local restart`.

**Update with Homebrew:** run `brew update && brew upgrade stillgreen`, then `sg-local restart` (or `brew services restart stillgreen` if you started it with `brew services`). You need both brew commands: `brew update` downloads the list of new versions, and `brew upgrade` installs them. Without `brew update` first, Homebrew may not know a new version exists yet and says you are up to date.

**Uninstall:**

1. Run `./sg-local uninstall`. It stops Stillgreen and deletes its settings, logs, saved logins and access code (it asks first).
2. In Slack, go to Settings and click **Sign out of all other sessions**.
3. Remove the extension in `chrome://extensions`, then delete the `Still-Green` folder.

## Run it in the cloud (advanced)

Stillgreen can run on an always-on server (Google Cloud's free e2-micro, Oracle Cloud, Fly.io, or any Docker host), so it keeps working when your laptop is closed. It needs some upkeep, a card on file for Google Cloud, and your Slack session then lives on that server. Follow the [cloud guide](docs/cloud.md).

## Privacy and security

- **Your login stays with you.** It is saved in `~/.config/slack-green-local/` in a file only your user can read, sent only to Slack, and never written to logs.
- **The website never sees it.** The dashboard page talks from your browser straight to your own Stillgreen.
- **You agree first.** The extension shows what it reads and captures nothing until you say OK. It sends your login only to the Stillgreen address you set.
- **Access code.** Only someone with your access code can see your status or change settings. On your computer, the control page is reachable only from that computer.
- **Always a checked connection to Slack.** There is no option to turn off certificate checks.
- **No analytics, no tracking.**

The Slack token and `d` cookie let anyone who has them act as you in Slack, so protect the computer Stillgreen runs on. Read the [privacy policy](docs/privacy.md) and the [threat model](docs/threat-model.md).

## For developers

```bash
./sg-local --version                          # sets up .venv the first time
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest -q                 # Python tests, against a fake Slack
npm install
npm run dev                                   # the dashboard website
npm run test:unit && npm run test:e2e         # JavaScript and browser tests
```

`sg_local/` is the program, the command line and the control page (Python). `app/`, `components/` and `lib/` are the dashboard (Next.js). `extension/` is the Chrome extension. `deploy/` has the cloud setup. See [AGENTS.md](AGENTS.md) and [docs/design-system.md](docs/design-system.md).

Bug reports, ideas and pull requests are welcome: [open an issue](https://github.com/laxmideepak/Still-Green/issues). Please never paste tokens, cookies or access codes.

## Disclaimer

Stillgreen is an independent project. It is not affiliated with Slack, or with slack.green. Use it only where you are allowed to.

[MIT license](LICENSE)
