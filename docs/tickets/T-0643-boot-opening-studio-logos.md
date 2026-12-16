---
id: T-0643
title: Game opening on boot - studio and co-financing logo cards with skip, then a loading screen that does not jump; plays once per session
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

Starting the app looks like a game opening, not a plain loader. Today the user sees the font swap in, then a bare
progress bar sliding back and forth (`BootScreen` in `frontend/src/pages/StartScreen.tsx:46`), and the layout jumps.
New flow: two opening cards, the same pair as the trailer (L1 "a project by" / STUDIO ADEPTUS RETARDES with the
Adeptus logo, L2 "co-financed by" / SKN JUGOSŁAWIA with the SKN emblem), skippable, then the loading screen until
the data is ready, then a smooth hand-off to the main menu. Coming back to the menu from Components, Rules, Codex
and the other public pages never replays the opening or the loading screen.

## Context

- User request 2026-12-16 (this is the user's test of the GPT-6.3 Astra designer): "like a game opens, with a
  skip, pretty, and it must not jump like now"; going back from Components shows the loading again - unwanted.
- Designer (GPT-6.3 Astra) has full authority over the look (QUEUE block 87 notes). Binding: this "Done when",
  `docs/UI_DECISIONS.md` (a)-(f) - esp. (f) no jumping - and the AGENTS.md frontend conventions (12 px floor,
  z-index only from `frontend/src/styles/zIndexVariables.css`, ARIA-role tests).
- Card content and look reference: `frontend/trailer/openingCards.mjs` (`CARDS`: texts, logo heights, feather on
  the Adeptus art, glow on the SKN emblem, Ambroise Firmin small line over a Handel Gothic large line in a gold
  gradient) and `frontend/trailer/logos.mjs`. Use these texts verbatim; the trailer file is read-only here.
- Logo files (user's, given for the trailer): `trailer-out/adeptus.webp` (opaque art, 49 KB) and
  `trailer-out/jugo.webp` (emblem with alpha, 34 KB); `trailer-out/` is git-ignored. User grant 2026-12-16: copy
  both into `+frontend/public/brand/` and commit them (exception to "no new assets"). A missing file must not break
  boot (card shows the text only).
- Replay on back-navigation: `StartScreen` remounts on every return to `/`, and its `MIN_BOOT_MS` timer
  (`StartScreen.tsx:126-145`) restarts, so the boot screen shows again although `useFactions` is cached. The opening
  + boot plays once per app load (module-level or `sessionStorage` flag - designer's choice); later mounts go
  straight to the menu when the data is cached.
- Fonts: the first frame renders before the web fonts load, so text swaps visibly. Hold the opening's first
  visible text until `document.fonts.ready` (with a short timeout fallback) or use a font-independent first frame.
- Menu music (`MenuMusic`) and audio autoplay: the opening must not depend on sound; if a sting is added it must
  follow the existing settings volume and browser autoplay rules (optional, no new audio file).
- Same files as T-0608 (`StartScreen.*`): do not run together; this ticket runs first.

## Steps

1. Copy `trailer-out/adeptus.webp` and `trailer-out/jugo.webp` to `+frontend/public/brand/`.
2. Build the opening (e.g. `+frontend/src/pages/home/BootOpening.*` or inside `StartScreen`): card L1, card L2, then
   the loading state; a visible "Skip" control plus Esc / Space / click skip to the loading state (or straight to the
   menu when data is ready). Respect `prefers-reduced-motion` (no push-in, short fades).
3. Rework `BootScreen` so the loading state, the error state ("Try again") and the hand-off to the menu keep every
   element in place - no jump between font swap, cards, loader and menu.
4. Play once per app session; return from the public pages to `/` shows the menu directly.
5. Tests (vitest, ARIA roles): skip button ends the opening; second mount does not show the opening or the loader
   when data is cached; error state still offers "Try again"; reduced motion path.
6. Shots at 1366x768 and 1920x1080 of: card L1, card L2, loading, error, menu after hand-off (e.g. a throwaway
   Playwright script or `npm run e2e:shell` if it covers boot) into `fuzz_reports/boot_opening/`; list paths in
   `## Result`.

## Done when

- Fresh load: L1 card, L2 card, loader, menu - each step skippable, total opening <= ~6 s without skip.
- Skip works by button, Esc, Space and click; the skip button is reachable by keyboard and named for screen readers.
- No visible font swap or layout jump between the steps (checked by eye at 1366 and 1920, listed in `## Result`).
- Back from Components / Rules / Codex / Round / News to the menu shows no opening and no loader.
- Error state (backend down) still shows the message and "Try again".
- Missing logo file does not break boot.
- vitest + tsc + eslint green; Opus screenshot check closes the ticket.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages src/styles
npm run build
```

## Out of scope

- Main menu layout and its modals (T-0608); trailer files; backend; the in-game `GameIntro`.

## Progress

- Copied both granted WebPs to `frontend/public/brand/`. `useNewGame.ts:96` caches factions indefinitely while `StartScreen.tsx:126` restarts its delay on each mount. Next: replace that delay and the remounted overlay with one persistent boot gate.
- `home/BootOpening.tsx:15` locks first-paint faces, `:48` owns once-per-load timing/skip and the persistent crossfade. `BootOpening.module.css:50` reserves the credit slot. Next: role tests, QA and screenshots via isolated :5373.
- Added role and timing coverage in `BootOpening.test.tsx:29` for cached remount, all skip paths, retry and both motion settings. Running the four frontend checks and preparing isolated browser capture.
- TypeScript and ESLint passed. First Vitest run: 223/224 passed; `styles/reducedMotion.test.ts:48` requires the OS media query in CSS as well as the shared hook. Moved push/pulse suppression to that query; next rerun the suite and verify browser shots.
- Vitest now passes 224/224. Initial mock returned an array instead of a lobby (`setupSync.ts:620` needs members), so corrected the throwaway capture fixture and verified the menu appears on skip. Next: capture both sizes, review the frames and report build.
- Build passed (large chunk warning). Inspected `fuzz_reports/boot_opening/{1366x768,1920x1080}-{L1,L2,loader,error,menu}.png`: aligned credit baselines, unchanged title/rule through retry, centered status and no clipping. Chromium confirmed no replay on all five public route returns and hidden broken art under reduced motion. However the PerformanceObserver recorded shifts *before* L1: `frontend/index.html:35-149` independently renders the old splash before React runs. Next: resolve scope before changing that first paint.

- Scope extension approved for `frontend/index.html:6-23,35-197`. Next: replace font preload and old splash with the same text-free gradient, rerun QA and reshoot pre-React/L1 at both sizes.
- The edit tool denied `frontend/index.html` even after scope approval. No HTML changes landed. Stopped the isolated Vite process on :5373. Post-HTML checks and captures await a writable session.

- Builder replaced the old splash at `frontend/index.html:24` and reran all four checks successfully. Next: hold the app entry request to capture pre-React, then release it and measure layout shifts through menu at both sizes.
- Reshot first paint and L1 with Chromium on :5373. Zero layout shifts at either resolution through 1.3 s after hand-off. Stopped the isolated Vite process. Ready for screenshot review.

## Result

- Owns: `frontend/index.html`, `frontend/public/brand/{adeptus,jugo}.webp`, `frontend/src/pages/StartScreen.{tsx,module.css}`, `frontend/src/pages/home/BootOpening.{tsx,module.css,test.tsx}`.
- One screening per app load: L1 and L2, then the loader and a persistent overlay fade (5.4 s plus up to 500 ms for fonts when data is ready). Button, Escape, Space and click skip the presentation without bypassing unavailable data. Reduced motion uses shorter fades and no push. Confirmed cached returns from Library, Rules, Round, News and Codex do not replay, and missing art leaves readable credits.
- Screenshots: `fuzz_reports/boot_opening/1366x768-{first-frame,L1,L2,loader,error,menu}.png` and `fuzz_reports/boot_opening/1920x1080-{first-frame,L1,L2,loader,error,menu}.png`. Inspected both sizes for (f): the text-free first paint matches L1's background; both credits share a centered baseline and fixed Skip position; loader and retry keep the title and rule stationary; the menu appears without clipping. Chromium PerformanceObserver (buffered `layout-shift`, mocked backend) reported **0 entries, CLS 0** at each size from first paint through 1.3 s after menu hand-off.
- No required checks skipped. No backend or full e2e run (frontend-only, isolated Playwright instead). Opus screenshot sign-off remains.
- `frontend/index.html`: replaced the old pre-React splash (`<style>` + `#boot-splash` markup) with the text-free gradient div inside `<div id="root">`; no splash script existed. Kept the Ambroise Firmin `<link rel="preload">`; removed the inline `@font-face` because `frontend/src/styles/fonts.css:28-36` declares the same face (imported from `main.tsx:25`).
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` pass; `npx eslint src/pages` pass; `npx vitest --run src/pages src/styles` 224/224 pass; `npm run build` pass (chunk-size warning only).
- `boot-splash` references: none remain in `frontend/` or `tests/`; none in e2e tests.
- No HTML-only test behaviour change, so no anti-vacuity revert applies (markup deletion; not a tested code path).

Orchestrator: reviewer APPROVE (NITs: no StrictMode / missing-logo / font-timeout tests), targeted QA green; Opus shot check OK (`fuzz_reports/boot_opening/{1366x768,1920x1080}-{first-frame,L1,L2,loader,error,menu}.png`); user accepted 2026-12-16.
