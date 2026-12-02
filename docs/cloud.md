# Run Stillgreen in the cloud (advanced)

Most people should run Stillgreen on their own computer. If you are comfortable
looking after a server, you can put Stillgreen on one that is always on, so it
keeps running when your laptop is closed.

> [!WARNING]
> **Before you choose the cloud:**
> - Google Cloud needs a **card on file**, even for the free server.
> - The **free tier has limits.** Going past them (for example the wrong disk type or region), or keeping a static IP address, can cost money.
> - The server's **IP address can change** when it stops and starts, and then the address changes too.
> - **You keep the server updated** and secure.
> - **Your Slack session lives on that server.** If someone breaks into it, they can act as you in Slack. That is more risk than keeping it on your own computer. See the [threat model](threat-model.md).

## Why a server, and why not Vercel?

Stillgreen has to keep **one connection to Slack open all the time**. Vercel
only runs short pieces of code that stop after a few minutes at most, so it can
not hold that connection. You need a small always-on server for Stillgreen.
It serves its own control page.

The server needs `https://`, because your access code and Slack login must not
cross the internet unencrypted (the extension refuses plain `http://` to
another machine). The
setup script gets a free HTTPS certificate automatically.

## Which server?

| Option | Cost | Notes |
| --- | --- | --- |
| **Google Cloud e2-micro** | Free within limits | One small always-on server in the US regions us-west1, us-central1 or us-east1. Needs a card on file. |
| **Oracle Cloud Always Free** | Free | Works with the same steps. Free servers are sometimes not available in a region. |
| **Fly.io** | About $2-3 a month | Easiest to set up; HTTPS included. No free plan for new accounts. |
| **A computer at home** (Raspberry Pi, old laptop) | Free | Use the normal [Quick start](../README.md#quick-start-5-minutes); it must stay on. |

Free plans that put the server to sleep when no one visits (for example
Render's free plan) do **not** work: a sleeping server drops the Slack
connection.

## Google Cloud (about 15 minutes)

1. Open <https://console.cloud.google.com/compute/instances> and click **Create instance**.
2. Pick **Region** `us-central1` (or `us-west1` / `us-east1`) and **Machine type** `e2-micro`.
3. Under **Boot disk**, click **Change** and pick **Standard persistent disk** (keep Debian and 10 GB). The default "Balanced" disk is **not** free.
4. Under **Firewall**, tick **Allow HTTP traffic** and **Allow HTTPS traffic**. Create the instance.
5. Click **SSH** next to the new instance, and run:

   ```bash
   sudo apt-get update && sudo apt-get install -y git
   git clone https://github.com/laxmideepak/Still-Green.git && cd Still-Green
   sudo sh deploy/setup-vm.sh
   ```

   The script prints your address and access code:

   ```text
     Address:      https://34-1-2-3.sslip.io
     Access code:  SG-ABCD-EFGH-JKLM
   ```

6. Open the address in your browser and sign in with the access code: that is your control page. Use the same two values in the extension, instead of `http://127.0.0.1:8765`. Then click **Capture from Slack** as usual.

### Your own domain

The setup script makes an address from the server's IP, such as
`https://34-1-2-3.sslip.io`. Have your own domain? Point it at the server and
run this instead:

```bash
sudo sh deploy/setup-vm.sh stillgreen.example.com
```

### Update to a new version

In the `Still-Green` folder on the server, run:

```bash
git pull && sudo docker compose up -d --build
```

### If the address changes

The server's IP address (and so the `sslip.io` address) changes if you stop and
start the server. Restarting it from inside (`sudo reboot`) keeps it. If it does
change, run `sudo sh deploy/setup-vm.sh` again and update the Stillgreen address
in the extension.

You can also keep the address with **VPC network → IP addresses → Promote to
static**, but check **Billing** afterwards: a static address may cost a little.

### Remove it

Run `sudo docker compose down -v` in the `Still-Green` folder, then delete the
server. In Slack, use **Sign out of all other sessions**.

## Fly.io (about $2-3 a month)

Install the `fly` command (<https://fly.io/docs/flyctl/install/>), then in the
`Still-Green` folder:

```bash
fly launch --copy-config --no-deploy --name your-stillgreen
fly volumes create stillgreen_data --size 1
fly deploy
fly ssh console -C "sg-local web --show-code"
```

The last command prints your access code. Your Stillgreen address is
`https://your-stillgreen.fly.dev`.

## Any other Docker host

With Docker Compose, Caddy sits in front of Stillgreen and gets the HTTPS
certificate:

```bash
echo "STILLGREEN_DOMAIN=your.domain" > .env
docker compose up -d --build
docker compose exec stillgreen sg-local web --show-code
```

Without Compose, build and run the image alone, and put your own HTTPS proxy in
front of port 8765:

```bash
docker build -t stillgreen .
docker run -d -p 127.0.0.1:8765:8765 -v stillgreen-data:/data stillgreen
```

## Good to know

- Your Slack login is stored on your server, in a Docker volume only the Stillgreen user can read. It is never sent to the Stillgreen website.
- After 10 wrong access codes in a minute, the server refuses more tries from that visitor for a minute. Other visitors are not affected.
- Schedules saved from the control page use your browser's timezone, so "9 to 5" means your 9 to 5 even though the server runs on UTC.
- Slack may notice that your login is used from a cloud server and sign it out. The **Needs you** card then tells you to capture it again. If it keeps happening, run Stillgreen at home instead.
- The `https://` address does not open? Check ports 80 and 443 are open (Google Cloud: **Allow HTTP/HTTPS traffic**) and run `sudo docker compose logs caddy` on the server. The first certificate can take a minute.
