---
id: T-0256
title: Night audit - open every decision window in the real UI, check it and photograph it
status: done
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

The user wants every window to appear where it should and be readable, without playing hundreds of games. This
ticket loads each saved game from the night fuzz runs (one per decision-window key), opens the table as the seat
that must decide, checks the window automatically and takes a screenshot at two screen sizes. In the morning the
user and the orchestrator scroll one gallery instead of playing.

## Context

- Snapshots: `fuzz_reports/windows/official/index.json` (T-0252), `fuzz_reports/windows/pax/index.json`
  (T-0253) and `fuzz_reports/windows/flows/index.json` (T-0258): key -> save files, seat that must decide. If
  T-0252 is not `review`/`done`, stop. A missing index (T-0253 or T-0258 not finished) is skipped and named in
  `## Result`.
- Goal of the user: 100 % of the windows. The report must therefore also list every decision kind the frontend
  can render (read the discriminator in `DecisionColumn.tsx` / `domains/offers/`) that no snapshot reached.
- E2E harness: `frontend/playwright.config.ts` (backend `scripts/e2e_server.py` on :8100 with a temporary saves dir,
  frontend :5273), fixtures `frontend/e2e/fixtures.ts` (JS/console errors fail the test). Loading a save:
  `POST /saves/load` (`src/api/routers/network.py:458`, HostOnly). `saves/` of the user must stay untouched.
- Decision UI: `frontend/src/**/DecisionColumn.tsx`, `frontend/src/domains/offers/` (`HandReactionPrompts.tsx`,
  `TimingWindowChips.tsx`), reaction pause banners (`ReactionPauseBanner.tsx`, `HeldPlayBanner.tsx`). Query by
  ARIA roles (`getByRole`).
- Never touch or stage trailer files of the parallel session (`frontend/trailer/**`, `docs/trailer/**`).

## Steps

1. `scripts/e2e_server.py` - optional `--seed-saves DIR`: copy the snapshot files into the temporary saves dir at
   start. No other change to the e2e backend.
2. `+frontend/e2e/audit/playwright.audit.config.ts` - a separate config (same servers, passes `--seed-saves
   ../fuzz_reports/windows`), so `npm run e2e` stays as fast as today. `frontend/package.json`: add
   `"e2e:windows"`.
3. `+frontend/e2e/audit/windows.audit.ts` - one test per snapshot (generated from both index files): load the save,
   open the table as the deciding seat, then at 1920x1080 and 1366x768 check that
   - the decision window is visible, inside the viewport and not covered by another element at its centre and
     at its primary button (`elementFromPoint`);
   - it has an accessible name, a visible title and at least one enabled action (button or a draggable card);
   - no text inside it is clipped (`scrollWidth > clientWidth` on text nodes, `scrollHeight` on non-scrolling
     boxes) and no font is under 12 px;
   - no JS or console error (the shared fixture).
   Screenshot each to `fuzz_reports/windows/shots/<content>/<key>__<width>.png`.
4. `+frontend/e2e/audit/gallery.mjs` - writes `fuzz_reports/windows/shots/index.html`: one row per key, both
   sizes side by side, failed checks in red text above the pictures.
5. `+docs/audit/2026-12-09/WINDOWS.md` - keys checked, keys failed with the failed check, keys that could not be
   loaded, frontend decision kinds no snapshot reached ("never seen"), and the gallery path.

## Done when

- `npm run e2e:windows` runs every snapshot, writes the screenshots and the gallery; failures are listed, not
  hidden by retries or skipped tests.
- `npm run e2e` still runs only the old specs.
- No change in `frontend/src/` and no change in `src/`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/audit
npm run e2e
npm run e2e:windows
cd ..
uv run ruff check scripts/e2e_server.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Fixing any window: the orchestrator turns the failures into design and logic tickets in the morning.
- `frontend/src/**`, `src/**`, trailer files of the parallel session.

## Result

### Changed files

- `scripts/e2e_server.py` — `--seed-saves DIR`. Seeds **only the saves the indexes under DIR name**
  (`*/index.json`, entries' `files`/`variants[].file`) into the temporary saves directory, not the
  whole fuzz folder: `POST /saves/load` ends with `get_saves`, which reads every `*.db` in the
  directory to describe it — 3,572 files made every load ~10 s (11.0 s measured) instead of 0.5 s.
  The temporary directory is removed on exit when seeding was on. No other change.
- `frontend/e2e/audit/playwright.audit.config.ts` — the sweep's own config: same two servers as
  `npm run e2e`, one worker (one backend holds one game), `--seed-saves fuzz_reports/windows`,
  `testMatch **/*.audit.ts`, no HTML report.
- `frontend/e2e/audit/windows.audit.ts` — one test per saved game (464), the seven checks per
  window, the expected-surface assertion derived from `tests/engine/fuzz.py::_primary_surface`, the
  sidecars and `catalogue.json`. Findings never fail a test; `afterAll` asserts the tooling worked
  (snapshots ran, ≥1 save loaded, ≥1 window rendered, screenshots written).
- `frontend/e2e/audit/gallery.mjs` — `fuzz_reports/windows/shots/index.html` (one row per key, both
  sizes, failed checks in red, reached/never-reached kinds).
- `frontend/package.json` — `"e2e:windows": "playwright test -c e2e/audit/playwright.audit.config.ts
  && node e2e/audit/gallery.mjs"`.
- `docs/audit/2026-12-09/WINDOWS.md` — the report.
- `docs/tickets/T-0256-decision-window-screenshot-sweep.md` — this section.
- Artefacts (git-ignored): `fuzz_reports/windows/shots/` — 928 PNGs (464 saves × 2 sizes, 934 MB),
  928 sidecars, `index.html`, `catalogue.json`.

### The sweep

`npm run e2e:windows` **464 passed** (`59.1 min`, one worker, while the 6-job arena run shared the
CPU), gallery built. 0 saves failed to load; 928 screenshots; 870 of 928 screens and 231 of 245 key
entries have at least one finding. All numbers and findings are in
`docs/audit/2026-12-09/WINDOWS.md`.

### QA

| Command | Result |
|---|---|
| `npx tsc --noEmit -p tsconfig.app.json` | exit 0, "No errors found" |
| `npx tsc --noEmit -p tsconfig.node.json` (covers `e2e/`, which `tsconfig.app.json` does not) | exit 0 |
| `npx eslint e2e/audit` | exit 0, no issues |
| `npm run e2e` | **12 passed** (5.2 min), only the old `*.e2e.ts` specs |
| `uv run ruff check scripts/e2e_server.py` | exit 0 |
| `uv run pytest -q tests/test_tickets.py` | 6 passed |
| `npm run e2e:windows` (full) | **passed once, 464/464** with the sweep code; the *final* re-run of the same command after the last two additive changes (`failed_requests` in the sidecars, catalogue coverage computed from the indexes) was **cut by user decision 2026-12-09** and not restarted. Those deltas were exercised by two targeted runs of the same config/spec (47 saves + 10 tests, all green) and the gallery was rebuilt from the completed sweep. |

Full-sweep numbers were re-read from the sidecars after the stop: 928 sidecars, all parse, 0 load
errors, 870 screens with a finding — identical to what `WINDOWS.md` records.

### Anti-vacuity

- **The seeding is load-bearing.** With `--seed-saves` removed from
  `playwright.audit.config.ts`, the same 10 `setup=SECRETS` tests still "pass" (findings do not fail
  a test), but `afterAll` fails exactly where intended:
  `windows.audit.ts:896` — `expect(counters.loaded, "at least one save loaded through POST
  /saves/load").toBeGreaterThan(0)` → **Expected: > 0, Received: 0** (1 failed, 9 passed, 18.7 s;
  every `POST /bot/saves/load` returned "Save not found"). With the flag restored the same 10 tests
  are green (10 passed, 1.2 min) and rewrite their sidecars with real data.
- **The checks fire on real data** — they are not vacuous: the same run produced 1,246 windows under
  12 px, 136 unnamed dialogs, 107 clipped-text windows, 9 covered primary actions and 1 window
  outside 1366×768, each with a concrete sample in its sidecar and in the gallery.
- No production code was changed, so there is no behaviour to revert beyond the seeding above.

### Skipped checks

- The final full `npm run e2e:windows` re-run (user decision 2026-12-09); see the QA table.
- Not run: the backend suite (no `src/` or `tests/` code changed by this ticket; `scripts/` only),
  the frontend unit tests (`frontend/src/` untouched) and `npm run build` (no import/asset change).

### Open questions

- `pendingOffers=deal` and `pendingOffers=pools` are the only decision kinds no snapshot of the three
  indexes reaches (`WINDOWS.md`, "Decision kinds no snapshot reached"). A snapshot for them needs a
  flow that opens a deal / token-pool offer (or a fuzz run that reaches one).
- One flows save (`test_minister_antiquities`) owns relic `absol_dynamiscore`; the source `absol` is
  not in `assets/enabled_sources.json`, so `GET /bot/relic/playable` 422s and the browser logs it.
  The save was written with a test registry that enables more sources than the shipped install —
  worth deciding whether flow snapshots must stay within the enabled sources.
- `ground.AFB` / `ground.RETREAT` are listed as unreached by the sweep's catalogue but are
  space-only in the rules; whether the frontend dispatcher should know that is a design question.

