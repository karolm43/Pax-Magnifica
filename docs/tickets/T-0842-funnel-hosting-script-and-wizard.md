---
id: T-0842
title: Host online with one command - built bundle in public mode behind Tailscale Funnel, plus a setup wizard
status: open
owner: builder
scope: mixed
created: 2026-12-21
---

## Goal

The user starts the online beta with one command on their PC: the built game runs in public mode and is reachable
at a stable free `https://<machine>.<tailnet>.ts.net` address. A one-time interactive wizard walks the user
through the steps only they can do (Tailscale account, enabling Funnel, creating the admin account). A short doc
says how to start, stop and invite people.

## Context

- Plan: `docs/plans/online-beta.md` (Solution row Address, Implementation decision 7). User decisions 2026-12-21:
  start for 0 zł on the user's PC; Tailscale Funnel now, own domain + Cloudflare Tunnel later (then only this
  script changes).
- Depends on T-0831 (`--public`), T-0832 (`create-admin` CLI), T-0835 (tables). Run the wizard only after T-0837
  so the user can log in at the end of it.
- Serving: the production bundle already serves `frontend/dist` + API on one port (`src/api/bundle.py:27-74`,
  `packaging/launcher.py:97`); `/static` serves `assets/` (`src/api/app.py:662-666`). Images are outside the repo
  (`uv run python -m src.audit.sync_assets --from <dir>`); the script checks they are present and warns if not.
- Funnel facts (checked 2026-12-21): free on the Personal plan, only `*.ts.net`, public ports 443 / 8443 / 10000
  only, beta, non-configurable bandwidth limit. Command shape: `tailscale funnel <local port>` (verify the current
  CLI syntax with `tailscale funnel --help` during the ticket; do not guess flags).
- Backend binds `127.0.0.1:8000` (`src/api/__main__.py:44-45, 285`) - fine: Funnel connects locally.
  `src/api/__main__.py` kills whatever holds :8000 on startup.
- Cookies: the session cookie is `Secure` when served over https (T-0832) - Funnel is https.
- The wizard follows the `wizard` skill (`.agents/skills/wizard/` or the global one): a bash script the user runs in
  Git Bash; it opens each URL, waits for confirmation, and never stores secrets in git.
- Docs: `AGENTS.md` says "Networked multiplayer only (LAN/ZeroTier)" - add the public mode line.

## Steps

1. `+scripts/serve_public.ps1` - build the frontend if `frontend/dist` is stale, check assets, start the backend in
   `--public` mode with the bundle, start / stop `tailscale funnel`, print the public URL; Ctrl+C stops both.
2. `+scripts/setup_online_wizard.sh` - install Tailscale (link), log in, enable HTTPS + Funnel in the admin console
   (links), create the admin account (`uv run python -m src.api.accounts create-admin`), first test start.
3. `+docs/ONLINE_HOSTING.md` - start / stop, invite a friend (admin panel), what to do when the PC sleeps, the
   bandwidth note, the later move to a domain / VPS (only this script changes).
4. `AGENTS.md` - one line in Architecture: public mode (`--public`) for the online beta, link to the doc.
5. Manual check recorded in `## Result`: the public URL opens the login page from a phone on mobile data; a
   tokenless request gets 401/403; first image load time noted (bandwidth limit).

## Done when

- Observable behaviour: one command puts the game online at the `.ts.net` address; a friend outside the LAN can
  register with an invite and play.
- Test: the manual check in step 5 recorded; `tests/test_public_mode.py` still green.
- Guard: `tests/test_bundle.py` green.

## QA

```bash
uv run pytest -q tests/test_bundle.py
uv run pytest -q -k "public_mode or accounts" tests
git diff --stat AGENTS.md
```

## Out of scope

- Domain, Cloudflare Tunnel, VPS (later tickets); landing page (T-0843).
- Running the wizard on the user's behalf: the user runs it.
