---
id: T-0670
title: One gold, one type system and a guard that keeps them single
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

Every screen (boot opening, intro, main menu, lobby, game, battle, Chronicle, victory) shows the same gold and the
same fonts: the gold is the warm intro gold `#fca22b`, titles are Slider, quotes and lore are Ambroise Firmin, body
text is IBM Plex Sans, numbers are IBM Plex Mono. A test fails the moment someone adds another gold, another
title font or a new hard-coded colour, so the drift cannot come back. No layout or look redesign here - only the
sources of colour and type become one.

## Context

- User decisions 2026-12-17 (director session): "przyciski i czcionki w intrze oraz w menu maja inny zloty";
  the one gold is the intro gold `#fca22b`; titles Slider, quotes Ambroise Firmin, Georgia goes.
- Today there are at least four golds (explore 2026-12-17):
  - `frontend/src/ds/tokens.css:102-106` `--ds-cta #d6b25e`, `--ds-cta-hi #e2bf6c`, `--ds-cta-edge #e8c97a`,
    `--ds-cta-ink #1c1405`, `--ds-cta-rgb 214 178 94` (game buttons, STYLE.md "brass");
  - `frontend/src/styles/tiChrome.css:19-21,39-40` `--ti-gold-rgb 252 162 43`, `--ti-gold`, `--ti-gold-hi #ffd34a`,
    `--ti-cta` gradient, `--ti-cta-ink` (intro, menu);
  - `frontend/src/domains/chronicle/chronicleTokens.css:13-18` `--chronicle-gold-rgb 233 196 106`,
    `--chronicle-gold`, `--chronicle-gold-hi #fff3d0` (Chronicle, `pages/home/SagaCard`, `pages/public/round`);
  - local copies: `frontend/src/pages/home/Transmission.module.css:15` `--accent: #fca22b`,
    `frontend/src/domains/relics/RelicReveal.module.css:18` `--gold: 234 179 8`,
    `frontend/src/domains/chronicle/ChronicleBook.module.css:14` `--gold`.
- Gold literals (any of `#d6b25e #e2bf6c #e8c97a #e9c46a #fca22b #ffd34a`, `214 178 94`, `233 196 106`,
  `252 162 43`, `234 179 8`) appear in about 33 files; `rg -c` on 2026-12-17: `domains/setup/GameIntro.module.css`
  39, `domains/victory/VictoryScreen.module.css` 18, `domains/setup/FactionBackdrop.module.css` 16,
  `pages/MainMenu.module.css` 15, `domains/setup/FactionSummary.module.css` 12, `domains/network/LobbyBrowser.module.css`
  11, `domains/battle/BattleOverlay.module.css` 10, ... Re-run the `rg` in Step 1 for the full list.
- Fonts: `frontend/src/styles/fonts.css` declares Slider, Ambroise Firmin, Lazaxian, Handel Gothic.
  `frontend/src/styles/typography.css:27-29` `--font-display/-text/-data`; `frontend/src/ds/tokens.css:142-155`
  `--ds-font-*` and a second size scale `--ds-fz-*` / `--ds-lh-*` next to `--text-*` / `--lh-*`
  (`typography.css:33-47,64-68`); `frontend/src/ds/typography.tsx:21-23` and `frontend/src/ds/styleProps.ts:103-126`
  map "sm" differently. `--ti-font-title` = Handel Gothic (`tiChrome.css:43`), `--ti-font-serif` (`:44`),
  `--chronicle-font` = Georgia (`chronicleTokens.css:16`); literal `font-family` in
  `pages/StartScreen.module.css:232`, `pages/home/Transmission.module.css:344` (Georgia), and the files listed by
  `rg -l "Handel|Ambroise|Georgia" frontend/src`. `--ds-label-font` switches per theme
  (`frontend/src/styles/themeContract.css:69,85,129`).
- Brand exception: the wordmark `frontend/src/shared/ui/Logo.*` and the studio cards in
  `frontend/src/pages/home/BootOpening.*` may keep Handel Gothic / Lazaxian (they are logos, not UI text).
- Style rules: `frontend/src/ds/STYLE.md` (the in-game style contract) - it stays the one style document; this ticket
  adds its "single sources" rule. 12 px floor: `frontend/src/styles/minFontSize.test.ts`.
- `frontend/src/ds/tokens.css` is the one place that holds raw colour values for the app chrome; player colours,
  faction colours and theme files (`frontend/src/styles/*theme.css`) are out of this ticket.

## Steps

1. Inventory: `rg -n "<gold literals above>" frontend/src` and `rg -n "font-family" frontend/src`; paste the
   before counts into `## Result`.
2. `frontend/src/ds/tokens.css` - the gold family becomes the intro gold: `--ds-cta #fca22b`, `--ds-cta-rgb
   252 162 43`, `--ds-cta-hi #ffd34a`, `--ds-cta-edge` a lighter step of the same hue, `--ds-cta-ink` kept dark
   (check contrast >= 7:1 on `--ds-cta`, write the ratio in the comment); add `--ds-cta-deep` for the ember end of
   the old `--ti-cta` gradient (take the current `--ti-ember` value). Add `--ds-font-serif: "Ambroise Firmin",
   Georgia, serif`.
3. `frontend/src/styles/tiChrome.css`, `frontend/src/domains/chronicle/chronicleTokens.css` - every gold and
   font variable becomes an alias of a `--ds-*` token (`--ti-gold: var(--ds-cta)`, `--chronicle-gold-rgb:
   var(--ds-cta-rgb)`, `--chronicle-gold-hi: var(--ds-cta-hi)`, `--ti-font-title: var(--ds-font-display)`,
   `--ti-font-serif` and `--chronicle-font: var(--ds-font-serif)`). Keep the names so call sites keep working.
4. One size scale: `frontend/src/ds/tokens.css` `--ds-fz-*` / `--ds-lh-*` become aliases of the `--text-*` /
   `--lh-*` ladder in `frontend/src/styles/typography.css` (or the reverse - pick the one with more call sites and
   say which in `## Result`); `frontend/src/ds/typography.tsx` and `frontend/src/ds/styleProps.ts` map each size
   name to the same token. `frontend/src/styles/themeContract.css` - `--ds-label-font` is the same in every theme.
5. Replace literals with tokens in every file from Step 1: gold hex -> `var(--ds-cta)` / `-hi` / `-edge`,
   `rgb(<gold triple> / a)` and `rgba(<gold>, a)` -> `rgb(var(--ds-cta-rgb) / a)`; local `--accent` / `--gold`
   copies point at the tokens; literal `font-family` -> `var(--ds-font-display | -serif | -text | -data)`. Pure
   token swaps only - no spacing, size or layout change.
6. `+frontend/src/styles/tokenDiscipline.test.ts` - scans `frontend/src/**/*.{css,tsx,ts}` (skip tests) and fails on:
   (a) a gold literal from the list above outside `ds/tokens.css`; (b) a custom property whose name contains
   `gold`, `brass` or `cta` defined outside `ds/tokens.css` unless its value is a `var(--ds-...)` alias;
   (c) a literal `font-family` name outside `styles/fonts.css`, `styles/typography.css`, `ds/tokens.css` and the
   brand exception files; (d) more raw `#hex` / `rgb(` digits per file than recorded in
   `+frontend/src/styles/rawColourBaseline.json` (ratchet: a file may go down, never up; new files start at 0;
   the test prints how to lower the baseline).
7. `frontend/src/ds/STYLE.md` - a short "Single sources" section at the top: one gold (`--ds-cta` family, intro
   gold), one font per role (display Slider, serif Ambroise Firmin, text Plex Sans, data Plex Mono), sizes only from
   the one ladder, no colour literal outside `ds/tokens.css`, guard `tokenDiscipline.test.ts`. Replace "brass" with
   "gold" in its wording. `docs/UI_DECISIONS.md` - one line pointing at that section with the user decision date.

## Done when

- `rg` for the gold literals finds them only in `frontend/src/ds/tokens.css`; boot opening, main menu, lobby, game
  buttons, Chronicle and victory show the same gold (orchestrator shots at 1366 of boot, menu, lobby, a game window).
- Titles render in Slider and quotes in Ambroise Firmin everywhere except the brand exception; no Georgia as a
  first choice.
- `tokenDiscipline.test.ts` green; `### Anti-vacuity`: adding `color: #d6b25e` to any module and a
  `font-family: Georgia` both make it fail.
- `minFontSize.test.ts` and existing DS / styles tests green; no layout change visible in the shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/styles
npx vitest --run src/ds src/styles src/pages src/domains/chronicle src/domains/setup src/domains/victory
npm run build
```

## Out of scope

- Any layout, spacing, size or composition change (surface tickets T-0671, T-0672, T-0673 own the look).
- Player and faction colours, `frontend/src/styles/*theme.css` palettes, map rendering colours, unit sprites.
- The brand wordmark and boot studio cards (they keep their own faces).


## Result

### Inventory before (Step 1)

- Gold literal `rg -n` matches: 210 lines across 33 files (`rg -n "#d6b25e|#e2bf6c|#e8c97a|#e9c46a|#fca22b|#ffd34a|214 178 94|233 196 106|252 162 43|234 179 8" frontend/src -i`). Counts were largest in `domains/setup/GameIntro.module.css` (39), `domains/victory/VictoryScreen.module.css` (18), `domains/setup/FactionBackdrop.module.css` (16), `pages/MainMenu.module.css` (15), `domains/setup/FactionSummary.module.css` (12), `domains/network/LobbyBrowser.module.css` (11), `domains/battle/BattleOverlay.module.css` (11).
- `rg -n "font-family" frontend/src`: 520 lines across the frontend tree.
- Comma-form `rgba(214, 178, 94, ...)` / `rgba(233, 196, 106, ...)` / `rgba(252, 162, 43, ...)` variants were present in the Step 1 files and converted to `rgb(var(--ds-cta-rgb) / a)` per Step 5.

### Scale decision (Step 4)

`frontend/src/styles/typography.css` is the single size ladder (681 `--text-*` uses vs 258 `--ds-fz-*` uses): added `--text-xs..xl` and `--lh-xs..xl` there, made `--ds-fz-*` / `--ds-lh-*` in `ds/tokens.css` aliases of them, and made `ds/typography.tsx` / `ds/styleProps.ts` resolve the `xs..xl` size names to `--text-*` / `--lh-*`. `fontFloor.test.ts` now resolves the `--ds-fz-xs` alias before checking the 12 px floor.

### Changed files

- Core: `frontend/src/ds/tokens.css`, `frontend/src/ds/typography.tsx`, `frontend/src/ds/styleProps.ts`, `frontend/src/ds/STYLE.md`, `frontend/src/styles/tiChrome.css`, `frontend/src/styles/typography.css`, `frontend/src/styles/themeContract.css`, `frontend/src/domains/chronicle/chronicleTokens.css`, `docs/UI_DECISIONS.md`.
- New guard: `frontend/src/styles/tokenDiscipline.test.ts`, `frontend/src/styles/rawColourBaseline.json`.
- Step 1 / font token swaps (CSS modules): `domains/battle/BattleOverlay.module.css`, `domains/chat/FactionVoice.module.css`, `domains/chronicle/ChronicleBook.module.css`, `domains/chronicle/ChronicleButton.module.css`, `domains/dice/TableRoll.module.css`, `domains/game-shell/components/BottomHandDock/BottomHandDock.module.css`, `domains/game-shell/components/KeyMoments/KeyMomentStage.module.css`, `domains/library/ComponentsLibrary.module.css`, `domains/network/LobbyBrowser.module.css`, `domains/network/LobbyRow.module.css`, `domains/player/components/PlayerTab/board/FactionSheet.module.css`, `domains/player/components/PlayerTab/board/LoreButton.module.css`, `domains/relics/RelicForgePanel.module.css`, `domains/relics/RelicReveal.module.css`, `domains/setup/FactionBackdrop.module.css`, `domains/setup/FactionSummary.module.css`, `domains/setup/GameIntro.module.css`, `domains/setup/GameSetupOverlay.module.css`, `domains/setup/GlyphText.module.css`, `domains/setup/preview/FactionPreview.module.css`, `domains/setup/preview/FactionPreviewModal.module.css`, `domains/setup/preview/VoiceStrip.module.css`, `domains/setup/room/FactionBoard.module.css`, `domains/setup/room/FactionPoolModal.module.css`, `domains/setup/room/LobbyRoom.module.css`, `domains/setup/room/SeatRow.module.css`, `domains/setup/room/SettingsColumn.module.css`, `domains/victory/AchievementCard.module.css`, `domains/victory/Podium.module.css`, `domains/victory/VictoryScreen.module.css`, `ds/ds.module.css`, `pages/DevIndexPage.module.css`, `pages/MainMenu.module.css`, `pages/StartScreen.module.css`, `pages/home/Transmission.module.css`, `shared/ui/Logo.module.css`, `shared/ui/StrategyCardPicker/StrategyCardPicker.module.css`.
- Token-only TSX swaps: `domains/agenda/CouncilWindow.tsx` (`--att-rgb` fallback), `ds/fontFloor.test.ts` (alias resolution).
- Deliberate mapping notes: `234 179 8` in `RelicReveal` / `RelicForgePanel` became the one gold; the discard-warning amber in `BottomHandDock` mapped to `--ds-sig-warn` (identical value, preserves amber warning); `RelicReveal`'s fracture `--gold` renamed to `--tone-rgb` so the purple source stays distinct from the gold family; `--tone` / `--metal` / `--player` / `--accent` gold defaults point at `--ds-cta*`.
- Out of scope untouched: player/faction palettes, `*theme.css` palettes, map colours, unit sprites, wordmark/boot faces, `BootOpening.tsx`, `playwright.config.ts`, `start.ps1`.

### Anti-vacuity

- Temporary `color: #d6b25e;` added to `ds/ds.module.css`: `tokenDiscipline.test.ts` failed in test `(a) no gold literal outside ds/tokens.css` (`AssertionError` at line 112) and `(d) raw colour literals never outgrow rawColourBaseline.json` (`ds/ds.module.css: 8 raw colours > baseline 7`, line 169). Restored: `PASS (5) FAIL (0)`.
- Temporary `font-family: Georgia, serif;` added to `ds/ds.module.css`: failed test `(c) no literal font-family name outside font definitions and brand exceptions` with `ds/ds.module.css:363 font-family: Georgia, serif (georgia)` (`AssertionError` at line 157). Restored: `PASS (5) FAIL (0)`.

### QA

- `npx tsc --noEmit -p tsconfig.app.json` - passed, no errors.
- `npx eslint src/ds src/styles` - passed, no issues.
- `npx vitest --run src/ds src/styles src/pages src/domains/chronicle src/domains/setup src/domains/victory` - passed, `PASS (593) FAIL (0)`.
- `npm run build` - passed (`built in 2m 25s`; only expected missing `/font/*` and `/static/*` warnings + chunk-size warning).
- Additional touched-folder tests: `npx vitest --run src/domains/agenda src/domains/battle src/domains/chat src/domains/dice src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/KeyMoments src/domains/library src/domains/network src/domains/player/components/PlayerTab/board src/domains/relics src/shared/ui` - `PASS (1280) FAIL (1)`. The one failure is pre-existing and unrelated: `src/domains/network/LobbyScreens.test.tsx` "identifies matching saves by file and previews standings only for readable rows" sees `/bot/audio/manifest` from the existing `playUi("open")` in `ds/overlays.tsx` (AppModal), not from this ticket's CSS/token changes; also fails when run alone on a fresh module cache.
- Skipped: orchestrator 1366 screenshots (not a builder check).
- Opus shot check: OK (`fuzz_reports/shell/shots/{menu,lobby-room,settings}__1366.png`, e2e:shell 22 passed): one gold on titles, CTA and tabs, Ambroise quote, no layout change.
