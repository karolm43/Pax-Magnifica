---
id: T-0540
title: Faction preview - abilities first, then leaders, lore, voices; quote above a centred portrait on a starfield
status: open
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
