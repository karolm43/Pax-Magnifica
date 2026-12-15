---
id: T-0611
title: Main-menu transmission - prev/next arrows by the quote block, whole quote fades in
status: done
owner: builder
scope: frontend
created: 2026-12-15
---

## Goal

In the main-menu transmission the player can step to the previous / next faction with two small arrows next to the
quote block, and the quote appears as one soft fade instead of the word-by-word unveil.

## Context

- User request 2026-12-15 (orchestrator session, answers to two questions): "add arrows to switch faction portraits
  in the main menu"; "I don't like the quote text entrance animation". Chosen: small `‹ ›` arrows by the quote block
  (next to the faction name / speaker); a click pauses the auto-rotation for a while. The quote appears as a whole with
  a soft fade-in of about 0.6 s, no movement and no blur.
- This reverses the T-0538 "no pause / arrows" decision for the arrows only (user decision 2026-12-15). T-0608 lists
  "no pause / arrows" under kept decisions - that line is superseded by this ticket.
- Code: `frontend/src/pages/home/Transmission.tsx` (channel index `:496`, auto-advance effect `:520-530`, StrictMode
  note `:524`); `Transmission.module.css` quote words `:373` (`wordUnveil`, per-word `--d` delays), keyframes `:376`,
  author `:360`, speaker `:518`, reduced motion `:569`, `:584`.
- Must run after T-0610 (same `Transmission.tsx`, `Transmission.test.tsx`) and before T-0608 (designer restyles the
  menu; it keeps these arrows and the fade).

## Steps

1. `Transmission.tsx`: two buttons `‹` / `›` (DS button styles, accessible names "Previous faction" / "Next faction")
   placed by the quote block; click = previous / next channel (wrapping), with the same static cut as an auto change;
   after a click the auto-advance timer restarts with a longer idle (e.g. 30 s) before it resumes. Keyboard reachable.
   No sound on change unless the existing click-to-play voice path already applies.
2. Quote: drop the per-word split / `wordUnveil` stagger; the whole quote block fades in once per channel
   (~0.6 s, opacity only). Keep the author / speaker timings sensible (author right after the quote, no 2.6 s wait).
   Reduced motion: no animation.
3. Tests (`Transmission.test.tsx`, by role): next / previous change the shown faction and wrap; a click resets the
   auto-advance (fake timers); quote rendered as one text node block (no per-word spans).
4. Shots: `npm run e2e:shell` screen `menu` at 1366 and 1920 -> `fuzz_reports/shell/shots/menu__{1366,1920}.png`.

## Done when

- Arrows switch factions both ways, wrap, are keyboard reachable and pause auto-rotation; the quote fades in as a whole;
  vitest green; shots show the arrows by the quote block without overlapping the portrait or the menu.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages
```

## Out of scope

- Menu restyle (T-0608), DS factions (T-0610), portrait framing.

## Result

Changed files:
- `frontend/src/pages/home/Transmission.tsx` — prev/next arrow buttons (`‹` / `›`, DS `buttonClass("default", "sm")`, aria-labels `Previous faction` / `Next faction`) in a `.quoteRow` flanking the quote block; `stepChannel` wraps and sets `MANUAL_PAUSE_MS` (30 s) idle; auto-advance effect keyed on `autoDelay` and resets to `AUTO_ADVANCE_MS` on the next auto step; removed `UnveilQuote`/`quotePieces`/line measurement; `QuoteText` renders one plain block with `<wbr/>` after `~` only; static `REVEAL` timings (`quote` 980, `quoteFade` 600, `author` 1580, `speaker` 1960) passed as CSS vars.
- `frontend/src/pages/home/Transmission.module.css` — `.quote` opacity-only `quoteFade` (0.6 s) per channel; removed `.word` / `wordUnveil`; added `.quoteRow` + `.arrowButton`; author/speaker fallbacks moved to 1580 ms / 1960 ms; reduced-motion lists include `.quote` and `.arrowButton`.
- `frontend/src/pages/home/Transmission.test.tsx` — updated T-0601/0538 assertions to T-0611 and added tests for arrows (both ways, wrap, silent, flanking quote), 30 s pause then 12 s resume, pause reset on each click, single timer under `StrictMode`, whole-quote block without per-word spans, CSS fade/reduced-motion.

QA (from `frontend/`):

```text
$ npx tsc --noEmit -p tsconfig.app.json
TypeScript: No errors found

$ npx eslint src/pages
ESLint: No issues found

$ npx vitest --run src/pages
PASS (198) FAIL (0)
```

### Anti-vacuity

Temporarily disabled the production changes (no-op `stepChannel`, quote wrapped in a `<span>`, `.quote` `animation: none`) and ran `npx vitest --run src/pages/home/Transmission.test.tsx -t "T-0611"`:
- 7 failed / 4 passed / 34 skipped, e.g. `Transmission.test.tsx:679` (arrow next did not switch to `The Barony of Letnev`), `:695` (manual pause test did not switch), `:718` (pause-restart click did not switch), `:754` (`.quote` missing `animation: quoteFade 0.6s`).
Restored the changes and reran the full QA above: `PASS (198) FAIL (0)`.

Skipped:
- Step 4 shots (`npm run e2e:shell` menu at 1366/1920): skipped because ports `8100` and `5273` are busy (`BUSY: 5273,8100`; a designer/e2e run is using them).

Open questions: none.

### Attempt 2

Reviewer nits:
- Moved the arrow buttons out of the per-channel keyed subtree: `.quoteRow` is stable, only `.quoteBox` remounts with `key={quote-${textKey}}`, and the arrows have stable keys `prev` / `next`. Focus now stays on the clicked arrow across both manual clicks and auto-advance.
- Arrows are always visible: removed `animation: quoteFade ...` from `.arrowButton` (and `.arrowButton` from the reduced-motion lists); only the quote fades.
- Tests: added focus-retention tests (`toHaveFocus` after click and after auto-advance), arrow visibility CSS assertions, and a mocked-DS-channel wrap test (official + DS channels tracked by id).

QA (from `frontend/`):

```text
$ npx tsc --noEmit -p tsconfig.app.json
TypeScript: No errors found

$ npx eslint src/pages
ESLint: No issues found

$ npx vitest --run src/pages
PASS (201) FAIL (0)
```

Anti-vacuity (temporarily restored the keyed `.quoteRow`, re-added the arrow animation, and clamped arrow stepping instead of wrapping):
`npx vitest --run src/pages/home/Transmission.test.tsx -t "T-0611"` → `7 failed | 7 passed | 34 skipped`, including `Transmission.test.tsx:745` (clicked arrow node replaced), `:756` (auto-advance replaced arrow node), `:785` (`.arrowButton` contains `animation:`), `:1011` (DS channel backward wrap showed Hacan instead of Axis). Restored → full QA green above.

Shots: ports `8100`/`5273` were free, so ran `npm run e2e:shell`:
```text
20 passed (5.6m)
[gallery] 20 shell screens / 60 shots / 0 with findings
```
Menu shots written to `fuzz_reports/shell/shots/menu__{1280,1366,1920}.png`.
