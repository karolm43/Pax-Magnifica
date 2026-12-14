---
id: T-0598
title: Main menu quote block - no gap under the title, speaker button out of the title line, nicer quote
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The main-menu transmission block reads as one tight, centred unit under the portrait: the quote sits right under the
"Incoming transmission" title with no empty gap, the title line is centred because the speaker button no longer sits
beside it, and the quote itself looks finished (typography, spacing, a little ornament) without hiding the portrait.

## Context

- User request 2026-12-14 (screenshot, Mahact "KNEEL"): the overlay keeps a fixed height, so a short quote leaves a
  large gap between the title and the quote; the speaker button to the right of the title pushes the title off centre;
  the block "is not pretty enough" - rework the quote, the portraits themselves are fine.
- Markup `frontend/src/pages/home/Transmission.tsx` (overlay, title, speaker button, quote, author); styles
  `frontend/src/pages/home/Transmission.module.css` (`.overlay` fixed height `clamp(240px, 38vh, 320px)`, scrim,
  anchoring `left: clamp(...35.08svh...)` from T-0539 - keep the anchoring and the readability scrim).
- Tests `frontend/src/pages/home/Transmission.test.tsx` (query by role; the speaker button keeps its accessible name).

## Steps

1. `Transmission.module.css` - overlay height follows its content (no fixed height; bottom-anchored so the block grows
   upward), title, quote and author stacked with even spacing; long quotes (Deepwrought, Nekro) still wrap centred.
2. `Transmission.tsx` / CSS - move the speaker button out of the title line (e.g. a small round button centred under
   the author, or in a corner of the block) so the title is truly centred; same accessible name and behaviour.
3. Quote look: refined typography (quote marks as ornament, a thin accent rule or divider between title and quote,
   author in small caps), all from DS tokens; text >= 12 px; readable over bright art (keep the scrim / shadows).
4. Shoot the menu for at least Mahact, Muaat, Deepwrought, Nekro, Sol at 1366x768 and 1920x1080 (temp script, delete
   after), keep them as `fuzz_reports/shell/shots/t0598-menu-<faction>__<width>.png`.

## Done when

- No gap between title and quote for short quotes; title centred; speaker button reachable and labelled; long quotes
  wrap centred; nothing overlaps the menu column; shots listed in `## Result`; `npm run e2e:shell` 0 findings.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages/home src/styles
npm run e2e:shell
```

## Out of scope

- Portrait framing values (T-0539), menu buttons, other screens.

## Progress

- Read ticket, AGENTS.md, ANIMATIONS.md, DS tokens (`frontend/src/ds/tokens.css:137-164,197-199`), typography helpers.
- Next: `Transmission.tsx` (divider, speaker under author) + `Transmission.module.css` (content-height, tight stack, refined quote/author, round speaker) + tests. Keep `left: clamp(...35.08svh...)` (`Transmission.module.css:175`) and scrim/shadows.
- Finding: gap source is fixed overlay height + `justify-content:flex-end` + `quoteBox min-height:108px` (`Transmission.module.css:180-184,233`); off-centre title source is `.channelRow` placing speaker beside label (`Transmission.module.css:199-204`, `Transmission.tsx:270-305`).
- Done: `Transmission.tsx` — title alone, `.divider` ornament (aria-hidden), quote/author, then round speaker button (same aria-label/behaviour) centred under the author.
- Done: `Transmission.module.css` — overlay height follows content (bottom-anchored, grows upward), tight `var(--ds-space-xs)` stack; divider = 1px accent gradient + centre diamond; author small caps (uppercase, 0.22em, `--ds-fz-xs` = 12px); quote `clamp(var(--ds-fz-md),…,var(--ds-fz-xl))`, lh 1.5, `max-width:44ch`; kept `left: clamp(...35.08svh...)`, scrim radials and text shadows; narrow strip caps `max-height` instead of fixed height.
- Done: tests — stack order (P/SPAN/DIV/BUTTON), speaker after quote, CSS-text guards (no fixed height/min-height/channelRow, anchoring kept, round speaker, uppercase author). `npx tsc --noEmit -p tsconfig.app.json` clean, `npx eslint` on changed files clean, `Transmission.test.tsx` 18 passed.
- Next: `npx vitest --run src/pages/home src/styles`, `npm run e2e:shell`, per-faction screenshots (Mahact, Muaat, Deepwrought, Nekro, Sol × 1366/1920) via temp script, then `## Result`.
- Done: screenshots taken with a temp Playwright script (identity shuffle + accelerated/frozen auto-advance; script deleted after) on my own isolated servers; all 10 shots eye-checked — tight stack, centred title, long quotes wrap centred, nothing overlaps the menu column. Deepwrought shows no speaker button at either size: it has no voice clip in the bank (the pre-existing conditional, unchanged).
- Done: `npm run e2e:shell` — 12 passed, gallery `0 with findings`. (One Vite pre-transform error during the run was in the parallel session's mid-edit `frontend/src/domains/setup/creator/miltyAccept.ts:149` — not these files; the run still passed.)

## Result

- Files: `frontend/src/pages/home/Transmission.tsx` (title alone on its line; aria-hidden divider; speaker button moved under the quote/author, same accessible name `Play <faction> voice line` and behaviour), `frontend/src/pages/home/Transmission.module.css` (content-height bottom-anchored overlay — no fixed height, no reserved quote min-height; kept `left: clamp(...35.08svh...)` T-0539 anchoring, scrim radials and text shadows; tight `--ds-space-xs` stack; 1px accent divider with centre diamond; quote `clamp(var(--ds-fz-md),…,var(--ds-fz-xl))` lh 1.5 max 44ch; author small caps `--ds-fz-xs` (12px) uppercase 0.22em; round 36px speaker `border-radius:999px`; narrow strip uses `max-height` cap), `frontend/src/pages/home/Transmission.test.tsx` (stack-order + speaker-after-quote test by ARIA role, CSS-text guards).
- Shots (`fuzz_reports/shell/shots/`): `t0598-menu-mahact__1366.png`, `t0598-menu-mahact__1920.png`, `t0598-menu-muaat__1366.png`, `t0598-menu-muaat__1920.png`, `t0598-menu-deepwrought__1366.png`, `t0598-menu-deepwrought__1920.png`, `t0598-menu-nekro__1366.png`, `t0598-menu-nekro__1920.png`, `t0598-menu-sol__1366.png`, `t0598-menu-sol__1920.png` (taken under `prefers-reduced-motion` like the shell audit; temp script deleted).
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/pages` clean; `npx vitest --run src/pages/home src/styles` — 61 passed (8 files); `npm run e2e:shell` — 12 passed, 0 findings.
- Skipped: backend QA (frontend-only), `npm run build` (no imports/assets/Vite config moved), narrow ≤1100px strip screenshot (code-reviewed only; no shell-audit size covers it).
- For the orchestrator: nothing open in scope. Note the unrelated Vite pre-transform error from the parallel T-0537 session's `miltyAccept.ts` during `e2e:shell` (run still 0 findings).

### Attempt 2

- Opus shot check: gap gone, centred speaker good. Two findings to fix: (1) title wraps mid-word in hyphenated/long faction names ("GENE- / SORCERERS", "OF / MUAAT") — make the title two deliberate centred lines (kicker + larger faction name, no break inside a hyphenated name, fallback for very long names); (2) Deepwrought `~`-joined quote breaks inside words ("de/ep", "triump/hs") — insert a break opportunity after each `~` at render (presentation only, lore text unchanged), `overflow-wrap:anywhere` only as last-resort fallback.
- Next: `Transmission.tsx` (kicker/name spans, non-breaking hyphen in rendered name, `<wbr/>` after `~` letters in the decode layer) + CSS (`.channelKicker`/`.channelName`, narrow-strip wrap fallback, `overflow-wrap: break-word`) + tests (tilde breaks + unchanged text), then re-shoot ×5 factions ×2 sizes (overwrite `t0598-menu-*`), full QA.
- Done (attempt 2): title is now two centred lines — `.channelKicker` (`--ds-fz-xs`, letter-spaced) over `.channelName` (`--ds-fz-md`, `white-space: nowrap`, `hyphens: none`); rendered faction-name hyphens become U+2011 non-breaking hyphens; ≤1100px strip re-allows wrapping at spaces (`white-space: normal`) as the long-name fallback. `DecodeQuote` inserts `<wbr/>` after every `~` letter (presentation only; srOnly text untouched); quote CSS `overflow-wrap: anywhere` → `break-word` last-resort fallback.
- Done (attempt 2): tests — `<wbr/>` after every `~` with lore text unchanged, kicker/name spans with U+2011 name, CSS guards (nowrap/hyphens/kicker size/break-word, no `anywhere`). `tsc` clean, `eslint` on changed files clean, `Transmission.test.tsx` 20 passed.
- Next: re-shoot the five factions at both sizes (overwrite `t0598-menu-*`), eye-check, full QA (`eslint src/pages`, vitest home+styles, `e2e:shell` 0 findings).
- Done (attempt 2): re-shot all five factions at 1366/1920 (same temp-script method, script deleted, ports waited on — never killed); all 10 frames eye-checked: title is two centred lines with the faction name whole on one line (Mahact "GENE-SORCERERS" and Muaat 1366 fixed), Deepwrought breaks only after `~` at both sizes ("sing~ / deep~…", "triumphs~death~" whole).
- Done (attempt 2): full QA — `tsc --noEmit -p tsconfig.app.json` clean, `npx eslint src/pages` clean, `npx vitest --run src/pages/home src/styles` 63 passed (8 files), `npm run e2e:shell` 12 passed, gallery 0 findings. Status stays `review`.

Opus shot check: attempt 1 found faction names split mid-word in the title (t0598-menu-mahact__1920 "GENE- / SORCERERS", t0598-menu-muaat__1366) and Deepwrought's quote broken inside words; attempt 2 OK (`fuzz_reports/shell/shots/t0598-menu-mahact__1920.png`, `t0598-menu-deepwrought__1366.png`): title in two lines, no gap under it, speaker centred under the author, quote breaks only at the tildes.
