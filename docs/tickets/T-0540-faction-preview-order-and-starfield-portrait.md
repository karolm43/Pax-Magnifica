---
id: T-0540
title: Faction preview - abilities first, then leaders, lore, voices; quote above a centred portrait on a starfield
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The faction preview window (lobby and Codex page) reads top-down as abilities / summary, leaders, lore, and voices at
the bottom. The faction quote sits above the portrait; the portrait stands more to the centre of its column on a
starfield background instead of today's flat gradient.

## Context

- User decision 2026-12-14: order abilities -> leaders -> lore -> voices; quote over the portrait; portrait with a
  starry background and more centred.
- Markup: `frontend/src/domains/setup/preview/FactionPreview.tsx` - scene variant `:263-277` (portrait column
  `sceneMain` + side column: headerSlot, headerPlate, voices, lore, leaders, summary), page variant `:289-304`,
  lore `:216-219`, leaders `:224-233`, summary `:236-244` (`hideLeaders`); quote / header
  `frontend/src/domains/setup/FactionBackdrop.tsx:236-239` (`FactionHeader`), `FactionBackdrop.module.css:307-313`.
- Styles: `frontend/src/domains/setup/preview/FactionPreview.module.css` - scene grid `:180-193` (radial gradient +
  `--ds-ground-2`), `.sceneMain` `:195-203` (flush left / bottom), `.stageInner` `:205-214`, side column `:230`.
- Starfield to reuse (no new asset): `extra/starfield.png` (`frontend/src/shared/assets/assetManifest.json:4186`, used
  in `frontend/src/domains/agenda/CouncilWindow.tsx:38`) or the CSS star layers in
  `frontend/src/domains/player/components/PlayerTab/board/PlayerBoard.module.css:10-20`.
- The Codex page uses the same scene: `frontend/src/pages/public/codex/FactionCodexPage.{tsx,module.css}`.
- Tests touching order or headings: `frontend/src/domains/setup/preview/*.test.tsx`,
  `frontend/src/pages/public/codex/*.test.tsx` (update them to the new order; query by role).

## Steps

1. `FactionPreview.tsx` - side column order: header slot, summary (abilities, units, techs - with its starting-tech
   chooser), leaders, lore, voices. Page variant the same order. Quote (`FactionHeader` quote + author) rendered
   above the portrait in the portrait column.
2. `FactionPreview.module.css` - portrait column background = starfield (+ the faction accent glow kept subtle);
   portrait centred horizontally in its column, feet anchored at the bottom; quote block centred above it.
3. Update the preview / Codex tests for the order; shoot the lobby preview and the Codex page at 1366x768 and
   1920x1080 (`npm run e2e:shell`).

## Done when

- Order abilities -> leaders -> lore -> voices in both variants; quote above the portrait; starfield behind a centred
  portrait; shots clean (0 findings), text >= 12 px.
- vitest for the touched folders green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup/preview src/pages/public/codex
npx vitest --run src/domains/setup/preview src/pages/public/codex
npm run e2e:shell
```

## Out of scope

- Faction data, lore texts, voices behaviour; the lobby board (T-0541); main menu (T-0539).

## Progress

- Read `FactionPreview.tsx` (scene `:263-277`, page `:289-304`), `FactionPreview.module.css`,
  `FactionBackdrop.tsx/.module.css`, Codex page + tests. Grepped `FactionHeader` consumers:
  only `FactionPreview` uses it (picker/Victory/KeyMoment use `FactionPortraitLayer` only), so
  the quote move is scoped to the preview; `FactionPortraitLayer` gets an opt-in `centered`
  prop so Victory/KeyMoment (flush-left) are untouched.
- Next: order tests first (anti-vacuity: they must fail on the old order), then reorder +
  starfield/centred portrait, then QA (`tsc`, `eslint`, `vitest`; no `e2e:shell` yet).
- Anti-vacuity recorded: the new order/quote tests in `FactionPreview.test.tsx` were run
  BEFORE the implementation — 3 failed (page order, scene order, quote-above-portrait),
  3 passed. They assert summary -> leaders -> lore -> voices via `compareDocumentPosition`
  and that the heading shares a portrait-column container (not holding the summary) with
  the portrait img, preceding it.
- Implemented: `FactionPortraitLayer` opt-in `centered` (`FactionBackdrop.tsx/.module.css`,
  default unchanged for picker/Victory/KeyMoment); preview reordered (summary -> leaders ->
  lore -> voices, both layouts), quote plate centred above the portrait in `.sceneMain`
  (scene) / reserved band (page), starfield `url("/static/extra/starfield.png")` + subtle
  `--accent` glow on `.sceneMain`/`.stage`. Next: QA (tsc/eslint/vitest).
- QA done: `tsc` exit 0; `eslint` on preview/codex/FactionBackdrop exit 0 (one
  `require-await` in the new test fixed); `vitest` preview+codex 4 files / 32 tests pass,
  and the wider `src/domains/setup` run 17 files / 180 tests pass. `e2e:shell` NOT run
  (parallel builder on the same ports, per orchestrator).

## Result

- Order summary (abilities/units/techs + starting-tech chooser) -> leaders -> lore ->
  voices in both the scene and page variants of `FactionPreview`
  (`frontend/src/domains/setup/preview/FactionPreview.tsx`); header/footer slots keep
  their places (header slot first, footer last).
- Quote above portrait: in the scene layout the `FactionHeader` plate (name + quote +
  author) now renders centred in `.sceneQuote` at the head of the portrait column,
  stacked above the figure (never covering it); in the page layout it stays in the
  reserved `--quote-h` band above the centred figure. `FactionHeader` is only consumed
  by the preview (grep-verified), so no other surface changed.
- Centred starfield portrait: `FactionPortraitLayer` gained an opt-in `centered` prop
  (visible-figure centreing via the measured alpha inset, feet anchored at the bottom,
  layer right-fade dropped; default flush-left untouched for picker/Victory/KeyMoment).
  `.sceneMain` and the page `.stage` now use the existing
  `url("/static/extra/starfield.png")` (same asset as CouncilWindow/ProductionOverlay,
  no new asset) plus a subtle per-faction `--accent` glow; the preview no longer passes
  `softEdge`, whose right fade would eat into the centred figure.
- Tests: new ARIA-role order tests in `FactionPreview.test.tsx` (page + scene) and the
  quote-above-portrait-in-its-column test; order assertions added to
  `FactionCodexPage.test.tsx`. Anti-vacuity: the new tests were run before the
  implementation and all 3 failed on the old order (voices/lore/leaders before summary,
  quote in the side column after the portrait).
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` exit 0;
  `npx eslint src/domains/setup/preview src/pages/public/codex src/domains/setup/FactionBackdrop.tsx`
  exit 0; `npx vitest --run src/domains/setup/preview src/pages/public/codex src/domains/setup`
  17 files / 180 tests pass. Skipped: `npm run e2e:shell` (orchestrator: parallel builder
  holds the ports / rewrites the lobby audit) and `npm run build` (no imports, assets or
  Vite config moved — the CSS `url()` points at the existing `/static` asset).
- Screens to shoot when the orchestrator releases `e2e:shell`, each at 1366x768 and
  1920x1080:
  1. Lobby faction preview modal (seat pick, e.g. Hacan) at scroll top — quote plate
     centred above the centred portrait on the starfield in the left column; side
     column opens with "Abilities, technology & game start".
  2. Same modal scrolled to the bottom — leaders -> lore -> voices in that order, voices
     last above the pick bar.
  3. Codex faction page `/codex/hacan` at scroll top (same portrait/quote column,
     back link + "Try it" header slot, then the summary).
  4. Codex page scrolled to the bottom — leaders -> lore -> voices, then prev/next.
  The page (`layout="page"`) variant has no app surface, only tests.
- For the orchestrator to judge on the stills: dropping `softEdge` in the preview means
  portrait PNG edges are now hard against the column panel (intended — the column is its
  own frame — but worth an eye), and the <1200px stacked band now stacks quote over a
  shorter portrait.

### Attempt 2

- Opus shot check (attempt 1): order/quote/starfield right, one finding — hard vertical
  image-box edges on the starfield (codex-sol and faction-picker cuts at both sizes).
  Fix: `.portraitCentered` in `FactionBackdrop.module.css` (centred variant only,
  defined after `.portraitSoft`): symmetric horizontal feather (~14% each side, in
  image-box %) + ~7% bottom feather, body centre untouched; applied in
  `FactionPortraitLayer` when `centered`. Victory/KeyMoment `softEdge` unchanged.
- Next: QA (`tsc`/`eslint`/`vitest`), `npm run e2e:shell`, inspect
  `faction-picker__1366/1920` + `codex-sol__1366/1920` myself, plus one wide and one
  narrow portrait faction via a temporary local Playwright run (no audit changes).
- QA done: `tsc` exit 0; `eslint` exit 0; `vitest` preview+codex+setup 17 files /
  183 tests pass; `npm run e2e:shell` 7/7 passed, gallery "14 shots / 0 with findings".
- Inspected myself: `faction-picker__1366.png`, `faction-picker__1920.png`,
  `codex-sol__1366.png`, `codex-sol__1920.png` — no vertical cut lines; the rifle tip,
  left arm and bottom now feather into the starfield, body centre untouched.
- Wide/narrow check (temporary Playwright script, deleted after; servers on :8100/:5273
  started by hand and stopped; no audit files touched): wide = Deepwrought
  (`deepwrought.png` 1792x1672, width-bound), narrow = Muaat (`muaat.png` 1708x2400,
  height-bound) — both blend at both sizes, centre intact:
  `fuzz_reports/shell/shots/t0540-codex-deepwrought__1366.png`,
  `fuzz_reports/shell/shots/t0540-codex-deepwrought__1920.png`,
  `fuzz_reports/shell/shots/t0540-codex-muaat__1366.png`,
  `fuzz_reports/shell/shots/t0540-codex-muaat__1920.png`.
- Attempt-1 note superseded: the "hard portrait PNG edges" caveat above no longer
  applies — the centred variant feathers them; <=1200px band unchanged from attempt 1.

Opus shot check: attempt 1 found hard vertical image edges on the starfield (codex-sol__1366, faction-picker__1366/1920); attempt 2 OK (`fuzz_reports/shell/shots/faction-picker__1366.png`, `faction-picker__1920.png`, `codex-sol__1366.png`, `codex-sol__1920.png`, `t0540-codex-deepwrought__1366.png`): quote above a centred portrait, edges feathered into the stars, order abilities -> leaders -> lore -> voices, no top-bar overlap.
