---
id: T-0842
title: Host online with one command - built bundle in public mode behind Tailscale Funnel, plus a setup wizard
status: done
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

## Result

The first draft was rewritten. Its faults, so they do not come back: children ran in hidden windows (closing the
window would have left the funnel open), `tailscale funnel <port> off` is rejected by the current CLI, the temp runner
had no `__main__` guard (bot workers would have started the server again), and the host link went to a log file.

**Files:** `+scripts/serve_public.ps1`, `+scripts/setup_online_wizard.sh` (library part = the wizard template,
unchanged), `+docs/ONLINE_HOSTING.md`, `AGENTS.md` (one line; the file is git-ignored, so it is local only).

**Choices to review**

- Default port 8200, not 8000: `start.cmd` kills the holder of 8000 and puts the non-public server there, which must
  not land behind an open funnel. If 8000 is in use, the script asks (shared `saves/`).
- The default table uses `saves/online/lobby.db`, so the newest private game is not resumed online. Accounts and
  created tables stay in `saves/`.
- The host link is filtered out of the output; the admin account replaces it.

**Tailscale sources** (read 2026-12-23; Tailscale itself was not installed or run)

- https://tailscale.com/docs/reference/tailscale-cli/funnel (`funnel <port>`, `funnel status`, `funnel reset`),
  https://tailscale.com/docs/features/tailscale-funnel (requirements, "Add Funnel to policy", 10 minutes of DNS),
  https://tailscale.com/docs/how-to/set-up-https-certificates (DNS page, public certificate list).
- github.com/tailscale/tailscale, main: `cmd/tailscale/cli/serve_v2.go` (`isLegacyInvocation` rejects
  `funnel <port> off`), `ipn/ipnlocal/local.go` (`defer b.DeleteForegroundSession`: a foreground funnel ends when its
  command goes away), `serve_legacy.go` (`reset` clears the whole config).

**QA**

- `tests/test_bundle.py`: 8 passed. `test_public_mode`, `test_accounts`, `test_accounts_api`, `test_tickets`: 75 passed.
- `.ps1` in Windows PowerShell 5.1: 0 parse errors, no non-ASCII characters. Wizard: `bash -n` clean.
- `git diff --stat AGENTS.md`: empty, because the file is git-ignored.
- Real dry run (`-DryRun -Port 18200`): exit 0, HTTP 401 without a token, port freed, files in `saves/` unchanged.
- `npm run build` into a temp folder: passed (3 min 14 s).
- Live path with a stub `tailscale.exe`, a temp work folder and the build step switched off:

| Scenario | Outcome |
|---|---|
| Ctrl+C | funnel and backend gone, `funnel status` shown |
| Window closed (classic console window) | funnel and backend gone |
| Backend killed | funnel closed by the script; an idle bot worker process (no port) can stay behind |
| Port busy, Enter pressed | exit 1, the other listener untouched, no funnel call |
| Only `powershell.exe` killed | **funnel and backend keep running**; in the doc, with the manual command |

- Wizard: all stages traced with a stub and no browser; its PowerShell launcher ran the dry run, and opened the
  account command against a temp database (no account created, password entry not exercised).

### Anti-vacuity

- Backend with `--network` instead of `--public`: `REFUSED: the backend does not report public mode.`, exit 1, no funnel
  call.
- Backend without either flag and the first check inverted: `REFUSED: a request without a token got HTTP 200 instead of
  401/403.`, exit 1, no funnel call. The unchanged script passes both checks.

**Not done: step 5, the user's check**

1. Git Bash, repo folder: `bash scripts/setup_online_wizard.sh`; go through all 5 stages.
2. On the PC, open the printed `https://....ts.net` address: the login page appears; log in as the admin.
3. Phone with Wi-Fi off: open the same address; the login page appears. Note how long the first image load takes.
4. Phone, not logged in: open `<address>/bot/state`; expect "Join the game from the lobby first." (HTTP 401).
5. Create an invite, open it on the phone, register, join a table.
6. Press Ctrl+C: the status must list no address and the phone must no longer load the page. Start again, close the
   window instead, and check with `tailscale funnel status`.

**Open**

- Not tested: real Tailscale, waking from sleep, Windows Terminal (the window-close test used the classic console).
- The Admin section in the doc depends on T-0839, still in progress when this was written.
- `docs/README.md` does not list the new doc (outside this ticket's files).

### Orchestrator reading (written before the Muse reviews were opened)

QA repeated: pytest bundle + public mode + accounts + tickets 83 passed; `.ps1` 0 parse errors, 0 non-ASCII bytes; `bash -n` clean; nothing
listens on 8200; Tailscale is not installed on this PC. Both scripts and the doc read in full. The script was not run by the orchestrator.

1. No unsafe path found: loopback only, three checks before the funnel, both children end with the console, no foreign process is stopped,
   the host link is filtered out. The session cookie is `Secure` behind the tunnel (`accounts.py:111-117` reads the forwarded proto).
2. DECIDED by the user 2026-12-23: leave it as it is, no backend ticket (the art is on the internet anyway). `/static` serves all of `assets/` without a login (`app.py:1125`), so while the script runs anyone with the
   address can fetch the game art. The doc says it; closing it needs a backend ticket.
3. Nit: the wizard banner promises to "capture the values you copy back" and to remember them; this wizard stores nothing.
4. Nit: about 130 lines of the wizard are unused template helpers (env files, GitHub secrets).

### Reviews of Attempt 1 (both Muse Ember): CHANGES_REQUESTED

Muse as a reviewer: good. Both passes found a real hole the orchestrator had missed (point 1).

Rework, round 1:

1. BLOCKER: a funnel that was open before the script started is never noticed. Read `tailscale funnel status` before the build and again
   right before opening; if anything is already public, name it and stop. After the end, check that nothing is public and say so loudly if it is.
2. A committed test of the order "checks first, funnel last" with a stub `tailscale`: no funnel call when a check fails or a funnel is already open.
3. Port 8000 is refused, both as `-Port` and at the busy-port prompt.
4. While the funnel is open, check again that the port still belongs to our backend; otherwise close the funnel. Last check directly before opening.
5. Wizard: remove the unused template helpers and the false banner text; check that an admin account exists before the last stage; no
   "Setup complete" after a skipped or failed stage.
6. First run on a clean clone: missing `node_modules` is handled like in `start.ps1`; the start limit allows for a first `uv` sync.
7. Doc and header: window close is tested in the classic console only; how to end a leftover backend; `funnel reset` removes every
   funnel/serve setting; `create-admin` as the way back in; prerequisites.

Not taken: deleted files in the stale check, a separate `serve_bundle.py`, the dry-run temp folder after a kill.

### Attempt 2

Where this differs from the text of Attempt 1 above, this section is current.

1. `tailscale funnel status --json` is read before the build and again right before opening. The JSON is Tailscale's
   `ServeConfig` (`ipn/serve.go`; `runServeStatus` in `serve_legacy.go`): `AllowFunnel`, at the top level and in each
   `Foreground` session, marks what is public. A tailnet-only `serve` entry is therefore allowed. Empty, non-JSON or
   unknown content stops the start. After the end it is read again for up to 5 s; anything still public, or an
   unreadable status, gets a red warning. The script never runs `reset` or `off`.
2. `+tests/test_serve_public.py` (Windows only, 11 tests, about 80 s): the real script, unchanged and without a test
   option, in a temporary repo with a small fake backend and stub `tailscale` / `npm`. It asserts the order of the calls
   and that no process is left. The fake backend replaces ours; the real one is covered by `-DryRun` and
   `test_public_mode.py`.
3. Port 8000 is refused as `-Port` and at the prompt, with the reason.
4. Before opening, every listener on the port must be in our process tree. While open, the owner is compared about every
   0.8 s; the remaining gap is noted in a comment.
5. Wizard: unused helpers and the false banner are gone. An admin account (not blocked) is looked up through
   `AccountStore.list_accounts()`, printing nothing about it; without one the last stage is skipped. A skipped or failed
   stage ends in "Setup is NOT finished" and exit 1.
6. `npm install` runs if `node_modules` is missing. The first `uv` sync happens in the image check, which has no time limit;
   the backend limit is now 180 s.
7. Doc rewritten and shortened, with the points asked for.

**QA**

- `test_serve_public.py` 11 passed; bundle, public mode, accounts, accounts API and tickets 83 passed; `ruff` and `mypy` clean
  on the new test.
- `.ps1`: 0 parse errors in Windows PowerShell 5.1, 0 non-ASCII; wizard `bash -n` clean.
- `-DryRun -Port 18200` with the real backend: exit 0, HTTP 401 without a token, `saves/` unchanged.
- Ctrl+C and closing the classic console window, repeated with the stub: no process left; Ctrl+C also ran the end check.
- `Test-OwnsPort` directly: own child true, foreign process false, free port false.
- Wizard traced with stubs and a temp accounts database: no admin, failed account window, admin present, HTTPS not
  confirmed, input ending early. Only the fully confirmed run said "Setup complete"; the nick was never printed.

### Anti-vacuity (Attempt 2)

Each check was disabled in `serve_public.ps1`, the matching tests failed, and the file was restored (then 11 passed):

| Disabled | Failing assertion |
|---|---|
| status check before the build | 5 tests; the log no longer stops at the first status call |
| status check right before opening | `'GET /' == 'tailscale funnel status --json'` |
| public-mode check, tokenless check | `'REFUSED' in run.output` (one test each) |
| `Foreground` sessions | `'REFUSED' in run.output` |
| end check | `'STILL PUBLIC: ...' in run.output` |
| port owner watch | `'no longer belongs to our backend' in run.output` |
| port 8000 refusal | `'Port 8000 is refused' in run.output` |

**Deviation:** in the first run of the last row, the fake test backend listened on 127.0.0.1:8000 for a few seconds,
against the "nothing on :8000" limit. No process was stopped for it and the port is free. The fake backend now refuses to
bind 8000, so the test cannot do this again.

**Untested**

- Everything with real Tailscale, including its real status output; waking from sleep; Windows Terminal.
- `npm install` and a first `uv` sync on a real clean clone (`npm` was a stub).
- The busy-port prompt answered with 8000 (same check as `-Port 8000`), and a foreign program taking the port while the
  funnel is open (only the backend's death was run end to end).
- Step 5, the user's phone check: steps in the first `## Result`, still not done.

### Reviews of Attempt 2 (Muse Ember): ponytail APPROVE, code review CHANGES_REQUESTED

The blocker is closed. Orchestrator QA: 94 passed (new test 11, bundle, public mode, accounts, tickets), `ruff`, `mypy`, parse check and
`bash -n` clean; script, test, wizard and doc read in full, nothing listens on 8000 or 8200. The orchestrator missed point 1.

Rework, round 2:

1. Watch loop: one empty port reading must not end a healthy game. A different owner closes the funnel at once; no owner closes it only
   after 3 readings in a row.
2. Test: the literal `null` status (a PC without any Tailscale serve config) starts normally.

Not taken: port race in the test helper, a second account window after an early Enter.

### Attempt 3

1. Watch loop in `scripts/serve_public.ps1`: a different owner, or the end of our `uv` process, closes the funnel at the next
   reading. No owner closes it only after 3 empty readings in a row; a good reading resets the count. The loop now compares
   plain process ids (new `Get-PortPid`, also used by `Get-PortOwner`), because a failed process name lookup would have
   looked like a different owner. A foreign owner is still noticed in under a second, so the comment on the gap holds.
2. `tests/test_serve_public.py`: the "still public at the end" run now starts from the literal `null` status.
3. The tolerance is tested on the unchanged script, without a script option: the caller defines a `Get-NetTCPConnection` that
   plays fixed readings once the funnel is open. Cases: two hiccups of two empty readings (game goes on), three empty in a
   row (closes), foreign owner (closes on the first reading).

**QA:** `test_serve_public.py` 14 passed (about 100 s); `ruff` and `mypy` clean on it; `.ps1` 0 parse errors in Windows
PowerShell 5.1, 0 non-ASCII; `test_tickets.py` passed; nothing listens on 8000.

**Anti-vacuity** (script changed, test failed, script restored):

| Change | Failing test |
|---|---|
| closes after 1 empty reading (old behaviour) | `hiccups`: `'The funnel stopped' in run.output` |
| a good reading does not reset the count | `hiccups`: same assertion |
| empty readings never count | `nobody`: `'no longer belongs to our backend' in run.output` |
| a foreign owner is ignored | `foreign`: same assertion |
| `null` not accepted | `still_public`: the script refused to start |

**Untested:** a real hiccup over a session of several hours (the readings are simulated), and Ctrl+C / window close were not
repeated, as the shutdown code did not change. Otherwise as in Attempt 2; the user's phone check is still not done.

### Review of Attempt 3 (Muse Ember): no blocker, no should-fix

Only the changed loop was reviewed (ponytail had approved Attempt 2). The answer had no VERDICT line; the orchestrator reads it as APPROVE.
Orchestrator QA: `test_serve_public.py` + `test_tickets.py` 20 passed, `ruff`, `mypy`, parse and ASCII checks clean, 8000 and 8200 free.

- Left as a nit: `$listener` is read before the last ownership check; one empty reading exactly there would close the game right after the
  start (safe direction, start it again).
- Seen by the first review, for the director: the online server may still answer the LAN lobby discovery although nobody there can join it
  (`src/api/__main__.py:251`; read in the code, not tried).
- Step 5 (real Tailscale and a phone) is the user's and still open; closed as built, not as proven online.
