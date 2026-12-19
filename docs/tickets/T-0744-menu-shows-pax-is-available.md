---
id: T-0744
title: Main menu shows that the PAX 1.1 expansion exists and can be turned on
status: done
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

A player who opens the main menu sees, without scrolling, that an optional expansion (PAX 1.1) exists, whether it is on
or off, and how to turn it on. Today the only PAX switch sits at the very bottom of the scrolling menu, under the Learn
tiles and the saga card, and nobody finds it.

## Context

- User decision 2026-12-19 (Polish): "w menu nikt nie widzi tego paska jak się zescrolluje z PAX; niech będzie
  informacja, że można". v1 is official content; PAX is the optional DLC, off by default (T-0742, T-0743).
- Menu: `frontend/src/pages/MainMenu.tsx` - hero + nav `:180-256`, `.below` block `:260-282` (Learn tiles, `SagaCard`,
  the "Expansions (DLC)" section with `PaxDlcTile` `:273-281`); `.layout` scrolls (`MainMenu.module.css:12-15`).
- Tile: `frontend/src/shared/ui/PaxDlcTile.tsx` (+ `.module.css`, `.test.tsx`); the creator uses the same tile
  (`frontend/src/domains/setup/creator/LobbyCreator.tsx:517-551`) - same game object, same component.
- Constraints: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md` (single sources, one gold), 12 px floor, layers only
  from `frontend/src/styles/zIndexVariables.css`, tests by ARIA role. Viewports 2560x1440 first, then 1920x1080,
  1366x768, 1280x720.
- Depends on T-0743 (copy and behaviour of the switch).

## Steps

1. Baseline shots of the main menu at the four viewports (scrolled to top), PAX off and on.
2. Make the expansion visible above the fold: its existence, on/off state and the way to switch it. The form (badge,
   hero line, nav caption, moved tile...) is the designer's choice; one switch only, no second toggle that can
   disagree with the first.
3. Update `frontend/src/pages/MainMenu.test.tsx` / `PaxDlcTile.test.tsx`: the PAX state is reachable by role from the
   top of the menu.
4. Verification shots of the same set; `## Result` lists what was checked per viewport.

## Done when

- At all four viewports, scrolled to top, the menu shows PAX 1.1 and its state; switching works from there or leads
  straight to the switch.
- Tests green; no text under 12 px; no colour or z-index literal.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/shared/ui
npx vitest --run src/pages src/shared/ui
```

## Progress

- Done: compact `PaxDlcTile` variant; the Expansions (DLC) region moved from `.below` into the hero brand block.
- Done: first shot run found "Settings" below the fold at 1920x1080 (bottom 1080), 1280x720 (733) and both
  Continue cases (778 / 803). Cause: auto UI scale 0.85 makes 1280x720 ~847 layout px tall, so the lh-max-800
  rules never fire, and 1080p had no compact rule at all. Fixed in `MainMenu.module.css` / `PaxDlcTile.module.css`
  (see Result), re-shot, all green.
- Done: anti-vacuity, unit QA, final shots. Nothing next.

## Result

Design: the one PAX switch moved from the bottom of the scrolling menu into the hero and now closes the brand
block (logo, tagline, pitch, then the strip), above the nav. It is a compact strip of the same `PaxDlcTile`: icon
well, "PAX 1.1", Off/Enabled tag, "Expansion" kicker, the T-0743 copy and the switch. It is dim when off (one ink
step brighter than the lobby tile, so it still reads as available) and lit gold with the existing activation when
on. The section under the hero is gone, so there is still only one switch.

Files:
- `frontend/src/shared/ui/PaxDlcTile.tsx`, `.module.css`: `compact` prop (`data-size="compact"`, 26 px icon in a
  34 px well, 6 px padding, kicker instead of the subtitle, `text-wrap: pretty` on the description so "1.1." is
  not orphaned at 2560); no colour or z-index literals.
- `frontend/src/pages/MainMenu.tsx`, `.module.css`: region "Expansions (DLC)" inside `.brand` (no extra column
  gap; `margin-top` 10 px, 6 px at lh-max-940); `.dlcTitle` removed. Space paid back: at lh-max-1200, menuColumn
  `padding-top` is clamp(28px, 4.4vh, 48px) and nav rows are 6 px; at lh-max-940, rows are 3 px (was 5), the
  divider margin is 4 px and the column gap is clamp(14px, 3vh, 32px). The 2560x1440 look is unchanged.
- Tests: `MainMenu.test.tsx` (the region comes before the nav and the Learn tiles, shows the name, state and
  kicker, there is exactly one `switch "PAX"`, and a guest sees it too); `PaxDlcTile.test.tsx` (compact variant).

Anti-vacuity: with the strip moved temporarily into `.below` after `<LearnTiles />`, `MainMenu.test.tsx > shows
PAX 1.1, its state and the one switch above the nav (T-0744)` failed (`AssertionError: expected +0 to be truthy`,
1 failed / 18 passed). After the restore, 19/19 passed.

QA (final): `tsc --noEmit -p tsconfig.app.json` clean; `eslint` on the 4 changed TS files clean;
`vitest --run src/pages src/shared/ui src/styles` 45 files / 469 tests passed; `pytest tests/test_tickets.py` 6
passed.

Screenshots: a minimal Playwright script piped to node over stdin (no scratch file), with its own servers
(`scripts/e2e_server.py --port 8135`, `vite --port 5335`). Both servers were stopped afterwards. Each shot is
scrolled to top after a 1.8 s settle. For Continue, `/saves` was stubbed with one `current` save
(Round 3 · Action phase). Settings bottom is in screen px; the strip is in view in every shot and its smallest
text is 12 px in every shot:

| Shot (`fuzz_reports/visual/T-0744/`) | Settings bottom / viewport h |
|---|---|
| `menu-2560x1440-pax-off.png`, `menu-2560x1440-pax-on.png` | 1269 / 1440 |
| `menu-1920x1080-pax-off.png`, `menu-1920x1080-pax-on.png` | 996 / 1080 |
| `menu-1920x1080-pax-off-continue.png`, `menu-1920x1080-pax-on-continue.png` (extra) | 1028 / 1080 |
| `menu-1366x768-pax-off.png`, `menu-1366x768-pax-on.png` | 708 / 768 |
| `menu-1366x768-pax-off-continue.png`, `menu-1366x768-pax-on-continue.png` (extra) | 730 / 768 |
| `menu-1280x720-pax-off.png`, `menu-1280x720-pax-on.png` | 675 / 720 |
| `menu-1280x720-pax-off-continue.png`, `menu-1280x720-pax-on-continue.png` | 708 / 720 |

Checked by eye per viewport: the strip sits 10-17 px under the pitch and does not overlap or clip the logo,
tagline or pitch; it is right-aligned with the logo and as wide as the nav; Off and Enabled read clearly; the
switch is gold when on; no text is clipped. Not run: `npm run e2e:shell` (the full audit sweep; the menu was shot
with the script above instead). The e2e locator `getByRole("switch", { name: "PAX" })` (shell.audit.ts:824) is
unchanged.

## Out of scope

- The remembered setting and sync logic (T-0743); backend; the lobby creator's own layout beyond reusing the tile.

Opus shot check: OK (fuzz_reports/visual/T-0744/menu-1280x720-pax-on-continue.png, menu-1366x768-pax-off-continue.png, menu-1920x1080-pax-off.png): strip above the fold, Settings visible, no overlap, text readable.
