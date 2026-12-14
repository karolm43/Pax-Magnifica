---
id: T-0539
title: Main menu showcase - frame every faction portrait, centre the quote and the caption under the character
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

Every faction in the main-menu showcase looks deliberately framed: the character is a similar size and position from
faction to faction (enlarged or shrunk and shifted where needed - Deepwrought looks the worst today), and the quote and
the caption under the character are centred, not left-aligned.

## Context

- User decision 2026-12-14: portraits adjusted per faction (designer sets the values), quote and caption centred.
- Framing table + CSS variables from T-0538: `frontend/src/pages/home/portraitFraming.ts`, applied in
  `frontend/src/pages/home/Transmission.tsx` / `Transmission.module.css` (`--portrait-scale`, `--portrait-x`,
  `--portrait-y`).
- Left alignment today: `Transmission.module.css:163-178` (`.overlay` `align-items:flex-start; text-align:left`),
  `:203-213` (`.quoteBox`), `.author` `:226`; quote markup `Transmission.tsx:312-319`; portrait box `:64-79`
  (`object-position: left bottom`).
- Screenshots: `frontend/e2e/audit/shell.audit.ts` has a menu shot; to see every faction, temporarily drive the
  channel (e.g. a test-only query param or a loop in the audit) and shoot each at 1366x768 and 1920x1080.

## Steps

1. Shoot every faction channel at both sizes; list the bad ones (Deepwrought first).
2. `frontend/src/pages/home/portraitFraming.ts` - scale / x / y per faction until the figures sit consistently
   (head height and horizontal position roughly equal, nothing cropped at the top).
3. `frontend/src/pages/home/Transmission.module.css` - quote block and caption centred (text and box), under / over
   the character as fits the composition; no overlap with the menu buttons.
4. Keep `frontend/src/pages/home/portraitFraming.test.ts` ranges valid; re-shoot and keep the final shots in
   `fuzz_reports/shell/shots/`.

## Done when

- Shots of all factions at both sizes: consistent figure size / position, centred quote and caption, nothing clipped,
  text >= 12 px; `npm run e2e:shell` 0 findings.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages e2e/audit
npx vitest --run src/pages src/styles
npm run e2e:shell
```

## Out of scope

- Removing controls / stats (T-0538); faction preview window (T-0540); lobby (T-0537, T-0541).

## Progress

- Read ticket, `portraitFraming.ts` (empty table, neutral default), `Transmission.tsx`/`.module.css`,
  `MainMenu.module.css` (hero grid: `1fr minmax(440px,36vw)` — right menu column starts at ~64% width),
  `FactionBackdrop.tsx:35` (`portraitCandidates` chain).
- Measured every portrait file (alpha bbox, PIL): most are 1792×2400 (0.747, matches box); outliers
  deepwrought 1792×1672 (1.072 — `contain` in the tall box leaves ~30% empty at top), titans 0.880, cabal 0.837,
  muaat 0.712, arborec 0.740. Silhouette heights mostly 90–98% of canvas; nekro 76.8% (top 23.2%), ralnel 84.3%.
- Next: start isolated servers (:8100/:5273), drive the showcase with a TEMPORARY Playwright script
  (channels rotate every 12 s; seed order is shuffled — script waits for each faction's channel label
  or advances via waiting), shoot before shots at 1366×768 + 1920×1080, tune framing, centre quote.
- Done: before shots for all 32 factions × 2 sizes in `fuzz_reports/shell/shots/t0539-before/`
  (temp shooter in `%TEMP%\opencode-temp-shoot-t0539.mjs`, intercepts `GET /factions` with the real
  payload filtered to one faction; a copy inside `frontend/` crashed Vite's watcher with EBUSY — kept
  outside the project root). Worst: deepwrought (wide 1.072 canvas, figure low/small), nekro, crimson,
  ralnel, yin, titans, cabal (contained height 70–89% of the box, heads at 18–40% of hero height).
- Framing computed per faction from the alpha silhouette (PIL, alpha>128): scale so the silhouette is
  92% of hero height, `y` keeps the silhouette bottom anchored at the hero bottom, `x` centres the
  silhouette on the box centre, then shifts right just enough to cap left-edge cropping at 3% of box
  width. hacan is already at target (scale 1.011) and gets NO entry — `Transmission.test.tsx` (out of
  scope) asserts hacan renders the neutral framing.
- Next: write `PORTRAIT_FRAMING`, centre the quote/caption in `Transmission.module.css`, update
  `portraitFraming.test.ts` (its `afterEach` currently deletes every shipped entry; the deepwrought
  default expectation must change), re-shoot the problem factions and iterate.
- Done: `PORTRAIT_FRAMING` filled for 31 of 32 channels (hacan deliberate default); deepwrought tuned
  by eye from scale 1.4/x 10 to 1.38/x 13 so the tail fin stays in frame. Quote/caption centred in
  `Transmission.module.css`: overlay is a fixed 520px box centred at ~19.8vw (the portrait box centre),
  `align-items`/`text-align: center` through channel row, quote box, quote and author; ≤1100px strip
  centres the block in the strip. Measured: overlay centre 380px at 1920 (portrait centre 379px),
  276px at 1366 (portrait centre 272px); quote right edge ≤640px vs menu column from 1229px/875px.
- Done: final shots for all 32 factions × 2 sizes in `fuzz_reports/shell/shots/t0539-menu-<faction>__<w>.png`;
  reviewed as contact sheets — every figure's topmost element sits ~8–15% from the top, nothing cropped
  at the top, deepwrought's tentacles at ~20% (widest canvas; scaling to 8% would crop the tail/jellyfish).
- Done: temp shooter deleted from `frontend/` (Vite EBUSY crash), helper contact sheets deleted,
  dev servers on :8100/:5273 stopped (ports verified free).
- Next: QA — `tsc`, `eslint src/pages e2e/audit`, `vitest src/pages src/styles`, `npm run e2e:shell`.
- QA green (see Result). Ticket set to `status: review`.

### Attempt 2 progress

- Review findings: (a) quote readability over bright art (muaat orb/author, nekro laser — also check
  naalu/ghost/jolnar/arborec); (b) coverage test hardcodes ids and misses lore-only obsidian;
  (c) overlay centring via `19.8vw` clamp drifts off the portrait centre at 1920×1440 / 2560×1440.
- Ports 8100/5273 verified free (no foreign builder running); obsidian silhouette measured
  (1792×2400, top 3.7%, full width) → framing scale 1.016, x 0, y −0.8 by the same formula as attempt 1.
- Next: CSS scrim + `svh`-anchored overlay centre, lore-derived coverage test, re-shoot (incl.
  1920×1440 + 2560×1440 of muaat/nekro and obsidian), QA.
- Done: scrim = two soft radial pools on `.overlay` (alpha → 0 before every box edge; a linear layer
  was tried first and showed a rectangle edge, removed) + layered text-shadows on
  `.channelLabel`/`.quote`/`.author`. `.quote` also gained `width:100%` + `overflow-wrap:anywhere`:
  deepwrought's current lore quote is one `~`-joined token with no break opportunities and overflowed
  the centred box as a single line (caught on the re-shoot contact sheet).
- Done: overlay `left` now derives from the portrait geometry (`35.08svh` = ½·94%·1792/2400·100svh),
  clamped so the right edge stays clear of the menu column. Measured centre vs portrait-box centre:
  exact @1920×1080, 1920×1440, 2560×1440; 4px off @1366×768 and 1280×720 (hero slightly taller than
  100svh there). Transmission.tsx untouched — no DOM move needed.
- Done: coverage test derives channel ids from `FACTION_LORE` quote-bearing keys (same derivation as
  `Transmission.channelsFromLore`), hacan sole neutral allowlist entry with reason, snapshot via
  `structuredClone` + one shared restore helper. Anti-vacuity verified: deleting obsidian's entry
  turned the test red (`obsidian has a framing entry…`), restoring it green. Obsidian entry
  {1.016, 0, −0.8} added and shot (lore-only channel; shooter cloned a real faction payload shape).
- Done: re-shot all finals with the scrim (33 factions × 1920/1366 = 66 files, incl. new obsidian;
  plus muaat/nekro at 1920×1440, 2560×1440 and a 1280×720 centring check). Contact sheets reviewed:
  muaat title/author, nekro author (laser now dimmed behind the text halo), naalu, ghost, jolnar,
  arborec all readable; no hard scrim edge. One muaat shot caught a foreign builder's transient Vite
  error overlay (LobbyCreator.tsx mid-edit by T-0535) and was re-shot clean.
- Next: QA — `tsc`, `eslint src/pages e2e/audit`, `vitest src/pages src/styles`, `npm run e2e:shell`.
- QA attempt 2: tsc/eslint clean; vitest 181/182 (one foreign failure, see Attempt 2 below);
  `e2e:shell` 7 passed, 0 findings (ports were busy with T-0535's servers at first — waited, never
  killed foreign processes; mine stopped and verified free afterwards).

## Result

Files (only the in-scope ones):

- `frontend/src/pages/home/portraitFraming.ts` — `PORTRAIT_FRAMING` filled for 31 of 32 channels
  (arborec…yssaril; the three Keleres variants share the `keleres.png` framing). Values derived from
  each canvas's alpha silhouette: scale to a ~92%-of-hero silhouette height, bottom anchored via
  negative `y`, silhouette centred on the box via `x`, right-shift where upscaling would crop >3% of
  the box width off the left. Deepwrought {1.38, 13, −16.5} (was rendering at ~63% silhouette height),
  nekro 1.277, titans 1.194, ralnel 1.17, cabal/yin 1.123–1.125, all others 0.98–1.09.
- `frontend/src/pages/home/Transmission.module.css` — `.overlay` is now a fixed 520px box centred at
  ~19.8vw (the portrait box centre) with `align-items`/`text-align: center`; `.channelRow` and
  `.quoteBox` centre their content (quote box full overlay width, capped at 48ch); author inherits the
  centring. ≤1100px strip centres the block in the strip (`left:50%` + translate). Measured in the
  browser: overlay centre 380px @1920 (portrait centre 379px), 276px @1366 (portrait centre 272px);
  quote right edge ≤640px vs the menu column starting at 1229px @1920 / 875px @1366 — no overlap.
- `frontend/src/pages/home/portraitFraming.test.ts` — snapshot/restore of the shipped table around
  mutating tests; deepwrought expectation updated to its tuned entry; new test asserting every channel
  except hacan has an entry.

Shots (all in `fuzz_reports/shell/shots/`):

- Final: `t0539-menu-<faction>__1920.png` and `t0539-menu-<faction>__1366.png` for all 32 factions
  (arborec, argent, bastion, cabal, crimson, deepwrought, empyrean, firmament, ghost, hacan, jolnar,
  keleresa, keleresm, keleresx, l1z1x, letnev, mahact, mentak, muaat, naalu, naaz, nekro, nomad, ralnel,
  saar, sardakk, sol, titans, winnu, xxcha, yin, yssaril) — 64 files, reduced-motion (drift frozen).
- Before: `t0539-before/before-t0539-menu-<faction>__<w>.png` (64 files). Deepwrought before/after:
  `t0539-before/before-t0539-menu-deepwrought__1920.png` → `t0539-menu-deepwrought__1920.png`
  (and the `__1366` pair). Before: creature small, head at ~56% of hero height, empty top third.
  After: fills the left half, tentacles at ~20%, tail fin inside the left edge, quote centred under it.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/pages e2e/audit` — no issues.
- `npx vitest --run src/pages src/styles` — 19 files, 182 tests passed (incl. the out-of-scope
  `Transmission.test.tsx`, which still sees hacan's neutral framing).
- `npm run e2e:shell` — 7 passed; gallery: 14 shots, 0 findings.

Skipped: backend QA (frontend-only ticket); `npm run build` (no imports, assets or Vite config moved —
values in an existing table plus CSS only). No commit made; `frontend/e2e/audit/shell.audit.ts` untouched.

For the orchestrator to decide:

- hacan deliberately has NO framing entry (computed scale 1.011 ≈ neutral): the out-of-scope
  `Transmission.test.tsx` asserts hacan renders `{1, 0%, 0%}` exactly. Adding the 1.011 entry would
  need that test edited by its owner.
- deepwrought tentacles sit at ~20% rather than the ~8% target every other figure meets: its canvas is
  1.072-aspect, so reaching 8% (scale ~1.54) crops the tail fin and pushes the jellyfish into the
  quote/menu art. 1.38 keeps everything in frame; flag if the user wants it bigger anyway.
- Firmament is a group scene (heads at ~52% of its canvas) and Nekro/Yssaril have faint topmost
  elements above the visible head — both were framed by silhouette, so their visible heads sit a
  little lower than bust portraits. Left as formula-consistent; say the word if they should be pushed.

### Attempt 2

Code-review fixes (same three files; `Transmission.tsx` untouched — the `svh` formula made a DOM
move unnecessary):

- Readability (SHOT): `.overlay` gained a soft readable backing — two radial dark pools on the
  overlay background (main pool centred 50%/66%, second lower pool 50%/86% targeting the quote +
  author lines), both reaching alpha 0 before every box edge, plus layered text-shadows on
  `.channelLabel`, `.quote` and `.author`. A linear-gradient layer was tried first and removed: it
  ended in a visible straight rectangle edge. Checked on re-shot contact sheets (all 33 channels):
  muaat's "MUAAT" title line and author are now readable over the orb/gold suit, nekro's author is
  legible over the dimmed laser beam, and naalu/ghost/jolnar/arborec quotes sit readable over their
  bright areas. No hard scrim edge anywhere.
- Centring (SHOULD_FIX 2): `.overlay` `left` is now
  `clamp(0px, calc(35.08svh - 260px), calc(100vw - max(36vw, 440px) - 520px))` — 35.08svh is the
  portrait box centre from its own geometry (½ · 94% hero height · 1792/2400), so it holds at any
  aspect; the upper clamp keeps the right edge clear of the menu column. Measured overlay centre vs
  portrait-box centre: exact (0px) at 1920×1080, 1920×1440, 2560×1440; 4px off at 1366×768 and
  1280×720 (hero is a few px taller than 100svh there). Menu `Play` x ≥ 890px in all shots, overlay
  right ≤ 765px — no overlap.
- Coverage test (SHOULD_FIX 1 + NIT): `portraitFraming.test.ts` now derives channel ids from
  `FACTION_LORE` quote-bearing keys (same derivation as `Transmission.channelsFromLore`,
  `Transmission.tsx:53-62`), with hacan as the single documented neutral allowlist entry and
  count/membership anti-vacuity assertions. Snapshot is a `structuredClone`, restored by one shared
  helper from both `beforeEach`/`afterEach`. `obsidian` (lore-only channel the derivation exposes)
  got a real entry {scale 1.016, x 0, y −0.8} from the same silhouette formula and was shot.
  Anti-vacuity verified by hand: deleting the obsidian entry turned the test red
  (`obsidian has a framing entry… expected undefined to be defined`), restoring it green.
- Found on the re-shoot: deepwrought's quote overflowed as one line — its current lore text is a
  single `~`-joined token with no break opportunities (a parallel lore edit changed the hyphenated
  text that wrapped in attempt 1). `.quote` gained `width: 100%` + `overflow-wrap: anywhere`
  (breaks only words that don't fit); it now wraps centred at both sizes (one mid-word break
  "dea/th" at 1366).

Shots (`fuzz_reports/shell/shots/`, reduced-motion): finals re-shot for all 33 factions —
`t0539-menu-<faction>__1920.png` + `__1366.png` (66 files, obsidian included), plus centring checks
`t0539-menu-muaat__1920x1440.png`, `t0539-menu-muaat__2560x1440.png`, `t0539-menu-nekro__1920x1440.png`,
`t0539-menu-nekro__2560x1440.png` (and `__1280x720` pairs). Temp shooter deleted; my dev servers
stopped, ports verified free.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/pages e2e/audit` — no issues.
- `npx vitest --run src/pages src/styles` — 181/182 passed. The one failure is foreign:
  `FactionCodexPage.test.tsx` cannot find hacan lore text ("trade embargoes as punishment") because
  the working tree's `factionLore.ts` carries another builder's uncommitted lore rewrite (72+/75−,
  phrase absent — verified by grep) and the codex page is T-0540's area. My scoped files
  (`src/pages/home/*`, `src/styles/*`, incl. `Transmission.test.tsx`) all pass. Left to that owner.
- `npm run e2e:shell` — 7 passed, gallery 0 findings. Ports 8100/5273 were busy with T-0535's
  servers when I started QA; I waited for them to free (never killed foreign processes), then ran.
- `uv run pytest -q tests/test_tickets.py` (attempt 1) — 6 passed; ticket still `status: review`.

Skipped: backend QA and `npm run build` (frontend-only, no imports/assets/Vite config moved —
attempt 2 changes are CSS values + table/test data). No commit; `shell.audit.ts` untouched.

Opus shot check: attempt 1 found low quote contrast (t0539-menu-muaat__1366: title line on the orb, author on bright yellow; t0539-menu-nekro__1920: beam across the author line); attempt 2 OK (`fuzz_reports/shell/shots/t0539-menu-muaat__1366.png`, `t0539-menu-nekro__1920.png`, `t0539-menu-deepwrought__1366.png`, `t0539-menu-sol__1920.png`, `t0539-menu-muaat__2560x1440.png`, `t0539-menu-nekro__1280x720.png`): figures framed consistently, nothing cropped at the top, quote and caption centred under the portrait and readable, no overlap with the menu column.
