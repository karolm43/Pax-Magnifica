# Hosting the game online

One command puts the game on your PC online at a free, stable `https://<pc-name>.<tailnet>.ts.net` address, through
[Tailscale Funnel](https://tailscale.com/docs/features/tailscale-funnel) (beta). Friends need only a browser.

> **While the script runs, this PC is reachable from the internet.** Anyone who has the address can open the login
> page and load the game images. Your other files and the desktop are not published. Stop the script when nobody plays.

## Once: setup

You need Windows with [uv](https://docs.astral.sh/uv/), [Node.js 20+](https://nodejs.org/) and
[Git for Windows](https://git-scm.com/). In Git Bash, from the repo folder:

```bash
bash scripts/setup_online_wizard.sh
```

It covers Tailscale, HTTPS, Funnel and your admin account. The name of your PC becomes part of the address and stays in
a public certificate list for good.

## Start

In PowerShell, from the repo folder:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\serve_public.ps1
```

It builds the frontend if needed, checks that a request without a token is refused, and only then opens the funnel. The
`https://....ts.net` line is your address. Use it yourself too, not `localhost`: invite links copy the open address.

- It refuses to start if this PC already has an open funnel, and it refuses port 8000 (`start.cmd` uses that port).
- Do not run `start.cmd` at the same time: both servers would write to the same `saves/` folder.
- `-DryRun` runs the checks in a temporary folder, without a funnel.

## Invite a friend

Log in at your `ts.net` address, create an invite link in the lobby's **Admin** section and send it to one friend. The
friend opens it and picks a nick and a password.

**Login limit:** after 30 failed logins or registrations within 10 minutes, one internet address has to wait until those
10 minutes are over.

**Locked out?** Create another admin with a new nick, then reset the old password in the **Admin** section:
`uv run python -m src.api.accounts create-admin <new nick>`

## Stop

Press **Ctrl+C** in the script's window, or close the window (closing was tested in the classic console, not in Windows
Terminal). Tables are saved as you play and come back at the next start.

If you end only `powershell.exe` in Task Manager, the game and the funnel keep running. To check and clean up by hand:

```powershell
tailscale funnel status   # must not say "Funnel on"
tailscale funnel reset    # removes EVERY funnel and serve setting on this PC, not only the game's
Get-NetTCPConnection -LocalPort 8200 -State Listen | Select-Object OwningProcess   # a game still running?
taskkill /PID <OwningProcess> /T /F                                                # end it
```

## Landing page

`landing/` is a small static page with a Play button and your play hours. It stays online when this PC is off, so it is the
link to share first. It needs no build: open `landing/index.html` to see it.

**Fill in** the block marked `SETTINGS` in `landing/index.html`. Each value may stay empty:

| Value | Where | While empty |
|---|---|---|
| Game address | `href` of Play, starting with `https://` | "Not open yet", no link |
| Play hours | between the tags of `class="hours"`, on one line, with the time zone | "Not set yet"; leave no space or line break between the tags |
| Trailer | `src` of the frame: the **embed** address, starting with `https://` | no trailer, no request to another site |

Only the embed address works for the trailer, for example `https://www.youtube-nocookie.com/embed/VIDEO-ID`. A watch or share link
(`youtube.com/watch`, `youtu.be`) shows an empty frame.

The game address contains the name of your PC and tailnet. Everyone who opens the page can read it, and so can readers of the
repo if you commit the file with it.

**Publish** on the free plan of [Cloudflare Pages](https://developers.cloudflare.com/pages/get-started/direct-upload/):

1. In the Cloudflare dashboard open **Workers & Pages**, then **Create application**, **Get started**, **Drag and drop your files**.
2. Enter a project name. It becomes the public address `https://<project>.pages.dev`.
3. Drop the `landing` folder and deploy.

After a change, open the project, select **Create a new deployment**, choose production and drop the folder again. Files must stay
under 25 MiB, so the trailer is embedded, never uploaded. Check the trailer on the published page: a video host may refuse to
play in a page opened from disk.

## Good to know

- **Sleep** takes the game offline. If the address does not work after waking, restart the script.
- **Speed:** Funnel has a fixed bandwidth limit, so the first load of the images can be slow.
- **Images** come from your own `assets/` folder, not from the repo. The script warns if some are missing.
- **Moving later** to your own domain or a server changes only `scripts/serve_public.ps1`; take the `saves/` folder along.
