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

**Known limit:** at a public table the host currently holds two seats, so a real online game starts with one empty seat.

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

## Good to know

- **Sleep** takes the game offline. If the address does not work after waking, restart the script.
- **Speed:** Funnel has a fixed bandwidth limit, so the first load of the images can be slow.
- **Images** come from your own `assets/` folder, not from the repo. The script warns if some are missing.
- **Moving later** to your own domain or a server changes only `scripts/serve_public.ps1`; take the `saves/` folder along.
