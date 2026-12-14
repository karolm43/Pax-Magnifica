---
id: T-0528
title: Draft-table look - seat list left, portrait tiles centre, large map right, settings/chat under it
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The lobby looks like a draft table. The faction board in the centre has large portrait tiles (portrait, symbol, name,
complexity, a "taken" overlay in the seat's colour). The narrow seat list on the left reads at a glance: colour,
name, faction, map position, speaker, with the active seat clearly highlighted. The right column shows a large,
readable map preview with home positions and the speaker, and settings/chat tabs under it. A slim top strip is
reserved for the Milty pick order. Everything fits one screen at 1920x1080 and 1366x768 without page scroll (only the
board and the side tabs scroll), and the Start button is always visible.

## Context

- Logic and markup from T-0527: `frontend/src/domains/setup/room/{DraftTable,FactionBoard,SeatRow,LobbyRoom}.tsx`
  and their structural `.module.css`; the map is `SeatBoard.tsx` (moved out of settings).
- User decisions 2026-12-14: tabs in the centre + fixed map on the right + pick-order strip on top; seats as a narrow
  list on the left; settings and chat under the map. Milty will add "Slices" and "Positions" tabs and fill the strip -
  the layout must already look right with 1 tab (no tab bar) and with 3 tabs (render a dev-only 3-tab story in the
  test or a temporary local check, not shipped).
- Current styles: `frontend/src/domains/setup/room/LobbyRoom.module.css:8-25` (100dvh stage), `:186-191` (old
  three-column grid), `:220-229` (seat list scroll), `:336-382` (tabs under 1100 px); `SeatRow.module.css`,
  `SettingsColumn.module.css`, `SeatBoard.module.css`.
- Portrait fallback may show the faction icon when art is missing (`frontend/src/domains/setup/FactionBackdrop.tsx:35-46`)
  - tiles must still look intended.
- Preview window look (T-0526) - tiles feel like the same family (glass, gradients, typography).
- Design system `frontend/src/ds/`; z-index from `frontend/src/styles/zIndexVariables.css`; 12 px floor.
- T-0524 `docs/audit/2026-12-14/SHELL_REVIEW.md` has the "before" lobby findings - fix every lobby item listed there.

## Steps

1. `DraftTable.module.css` - grid: seats `clamp(240px, 17vw, 300px)` | centre `1fr` | right `clamp(340px, 26vw, 480px)`;
   order strip row on top (height 0 when absent); full `100dvh`, no page scroll.
2. `FactionBoard.module.css` - tiles `repeat(auto-fill, minmax(clamp(150px, 11vw, 210px), 1fr))`, 3:4 portrait crop
   with a name band, hover lift + focus ring, taken overlay (seat colour + label), "Choosing for" chip; expansion
   groups with sticky small headers; draw two shows the two tiles large and centred.
3. `SeatRow.module.css` + the seat list part of `LobbyRoom.module.css` - compact rows, active seat highlight, Start
   button pinned at the bottom of the column.
4. `SeatBoard.module.css` - map preview scales to the right column width, readable seat labels and speaker mark.
5. `SettingsColumn.module.css` - fits under the map as a tab with its own scroll.
6. Under 1100 px: tabs Board / Seats / Map / Settings / Chat (keep the existing fallback working).
7. Screenshots at 1920x1080 and 1366x768 (host with 2 bots; guest; draw two live) in the ticket result.

## Done when

- The board is the visual centre, the map is large and readable, the seat list shows every seat's picks at a glance.
- No page scroll at both widths; Start always visible; nothing clipped; all SHELL_REVIEW lobby findings closed.

## Progress

- Read ticket, SHELL_REVIEW SH-13..17, T-0527 room sources (DraftTable/FactionBoard/SeatRow/LobbyRoom/SeatBoard/SettingsColumn + CSS). Findings: DraftTable slots exist but seats col `clamp(260px,23vw,340px)` + nested scrollers (`.seats` overflow + `.seatList` overflow, LobbyRoom.module.css:225-234); FactionBoard tiles are horizontal rows `minmax(240px,1fr)` (FactionBoard.module.css groupTiles); SeatBoard is fixed-px geometry 264x282 (SeatBoard.tsx:42-45) so CSS-only scaling needs transform compensation; taken colour exists in data (`factionBoard.ts:79` `taken.colour`) but is not surfaced to CSS; SeatBoard has no speaker prop.
- Next: baseline `npm run e2e:shell`, then CSS restyle (+ listed minimal hooks), iterate on shots, QA.
- Done: restyle iterated over 4 e2e:shell runs until both lobby shots fit (see Result). QA green.
- Baseline e2e:shell green (6/6, 0 findings), shots in `frontend/fuzz_reports/shell/shots/lobby-room__{1366,1920}.png`: seat rows wrap to ~250px tall with huge dead gaps, seat 1 above the fold, lion art shows through centre tiles, right column map small (264px) above a long settings scroll. Minimal TSX hooks planned (CSS cannot reach these): DraftTable centre `Tabs` className; LobbyRoom side `Tabs` className + settings `Panel` className + `speakerIndex` pass to SeatBoard; FactionBoard tile `--taken-colour` style var (from `tile.taken.colour` via `colorAccent`) + `data-draw-two` on the tiles container; SeatBoard %-geometry + `aspectRatio` style (fixed-px geometry cannot scale in CSS) + optional `speakerIndex` prop (crown mark + title).
- Implemented hooks + full CSS restyle (DraftTable/FactionBoard/SeatRow/SeatBoard/SettingsColumn-adjacent LobbyRoom). First e2e:shell iteration: 1920 fits all seats, portrait tiles + large map good; 1366 seat 1 still scrolled out (rows too tall) and name truncated. Second iteration: compact rows (2-line grid, stacked identity, smaller plate/selects, sr-only bot labels <=1500px) still overflowed at 1366 - stacked identity cost a line/row.
- Next: <=1500px identity is one line with the rename input overlaid (hover/focus-within reveal); name/badges shrunk so "Auditor" fits at 1920. Re-run e2e:shell and read lobby shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup/room
npx vitest --run src/domains/setup src/styles
```

## Out of scope

- Table/board logic (T-0527), preview window (T-0526), main menu (separate ticket after T-0524).
- Milty slices/positions content and the pick-order strip content (next block).
- Backend.

## Result

Draft-table look landed (CSS + the listed minimal hooks, no behaviour change):

- `DraftTable.module.css` - grid `clamp(240px,17vw,300px) | 1fr | clamp(340px,26vw,480px)`, order-strip row on top (absent = 0), dark glass panels so nothing sits on the art (SH-16). Scroll owners: centre panel hidden (the FactionBoard owns the only centre scroll), side is flex with the active tab panel scrolling, seats column no longer scrolls as a whole. Under-1100px tab fallback kept.
- `FactionBoard.module.css` - 3:4 portrait tiles `repeat(auto-fill, minmax(clamp(150px,11vw,210px),1fr))` (art + name band: name, 2-line summary, complexity pips/label), hover lift + focus ring, "Choosing for: seat N" chip, sticky expansion headers (z-index `--z-app-header` from zIndexVariables.css), taken tile desaturated with the holding seat's colour border/badge, Chosen badge. `data-draw-two`: the dealt pair renders as two large centred tiles, headers centred.
- `SeatRow.module.css` + `LobbyRoom.module.css` - compact 2-line seat rows (identity/colour line, full-width faction plate, one compact controls strip), near-opaque ground so no text on art, active seat gold highlight, seat list the only seat-column scroll, Start pinned full-width at the column bottom (SH-13/14/15/16). At <=1500px rows compress further (plate sub-line and bot field labels visually dropped - selects keep aria-labels; rename input overlays the name line, revealed on hover/focus-within) so all 4 seats fit 1366x768 with seat 1 in view.
- `SeatBoard.module.css` + `SeatBoard.tsx` - board scales to the right column (percentage geometry + aspect-ratio + container-unit type sizes/icons, 12px floor), speaker seat gets a crown mark + gold glow + "Speaker" in its label. Also scales in the seat popover (`SeatPopover` consumer unchanged).
- `LobbyRoom.module.css` - settings/chat tabs under the map: tab list fixed, settings/chat panel owns its scroll (chat no longer a 90%-empty column, SH-17); map hint contrast raised.

Minimal TSX hooks (CSS alone cannot reach these; no behaviour change):
1. `DraftTable.tsx` - `className={styles.centreTabs}` on the centre `Tabs` (flex height chain so the board owns the scroll).
2. `LobbyRoom.tsx` - `className={styles.sideTabs}` on the side `Tabs`, `className={styles.settingsPanel}` on the settings `Panel`, `speakerIndex={room.settings.speakerIndex}` passed to `SeatBoard`.
3. `FactionBoard.tsx` - `--taken-colour` style var on taken tiles (`colorAccent(tile.taken.colour)`) and `data-draw-two` on the tiles container.
4. `SeatBoard.tsx` - %-geometry/`aspectRatio` style (fixed px cannot scale in CSS) and optional `speakerIndex` prop (crown + label).

Tests added/extended (by ARIA role): `LobbyRoom.test.tsx` (taken tile carries `--taken-colour`; draw-two container carries `data-draw-two`), new `SeatBoard.test.tsx` (speaker crown/label; null speaker crowns nobody), `DraftTable.test.tsx` (3 centre tabs Factions/Slices/Positions switch; the 1-tab no-tab-bar case already covered).

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/domains/setup` clean; `npx vitest --run src/domains/setup src/styles` 18 files / 166 tests passed. `npm run e2e:shell` 6/6 passed, 0 findings (4 iterations).

Shots read (all lobby shots at both widths):
- `fuzz_reports/shell/shots/lobby-room__1920.png` - all seats fit, portrait tiles are the centre, large map right, settings under it.
- `fuzz_reports/shell/shots/lobby-room__1366.png` - seat 1 in view, all 4 seats + Start visible, no page scroll.
- `fuzz_reports/shell/shots/faction-picker__1920.png`, `faction-picker__1366.png` - preview window (T-0526) unchanged, verified not restyled.
- `fuzz_reports/shell/shots/lobby-browser__1920.png`, `lobby-browser__1366.png` - untouched (out of scope).

Skipped checks: guest and live-draw-two lobby states are not produced by `e2e:shell` (host flow only), so no guest/draw-two screenshots; draw-two is covered by the `data-draw-two` hook test + existing LobbyRoom draw-two tests, guest by existing guest tests. The <1100px tab fallback was not photographed (harness shots are 1366/1920); its CSS is unchanged in behaviour. `npm run build` skipped (no imports/assets/Vite config moved).

For the orchestrator: at <=1500px the rename input reveals on hover/focus-within over the name line and bot select labels are screen-reader-only (aria-labels intact) - deliberate trade for the 1366x768 fit; flag if not acceptable. SH-09..12 (lobby browser) untouched, out of scope.

### Attempt 2

Reviewer fixes applied:

1. Rename input always visible/tappable at <=1500px: the hover/focus overlay is gone. `SeatRow.module.css` (<=1500px) now shows the input as its own line under the name — transparent with a subtle underline (gold on hover, accent on focus) — always visible and tappable/typable. Height paid back with tighter chrome (top bar, seats padding, start button, gaps) so the 4-seat 1366x768 shot still fits with seat 1 in view.
2. Bot labels visible: Difficulty/Personality captions (12px, uppercase) sit over their selects at <=1500px again (selects 24px tall).
3. Draw-two hint kept: `SeatRow.tsx` adds `plateSubOffer` when `seat.offer`; at <=1500px only that sub-line ("Draw two — pick one of your offers") shows, the other plate hints stay hidden.
4. `SeatPopover.tsx` passes `speakerIndex` through to its `SeatBoard` (fed from `room.settings.speakerIndex` in `SeatRow.tsx`), so the crown matches the map slot. Popover board size checked: the popover is 330px wide (12px padding) so the %-board renders ~306px wide (was fixed 264px) — fits, type stays >=12px via container units.
5. Test nits: `LobbyRoom.test.tsx` taken-tile assertion now equals `colorAccent(AVAILABLE_COLORS[1])` (the holding seat's colour); `DraftTable.test.tsx` 3-tab test retitled "hosts three centre tabs (Factions / Slices / Positions) and switches between them".
6. Six seats at 1366x768: NOT feasible without the seat-list scroll while keeping every control visible (measured with a temporary audit tweak — 6 players, bots on seats 5/6 — screenshot `fuzz_reports/shell/shots/lobby-room-6seats__1366.png`): the list scrolls (audit's Add-bot clicks scroll seat 6 into view; on load it starts at seat 1), Start stays pinned. At 1920 the overflow is only the last bot row's selects. The tweak was reverted (audit file clean in git status) and the 4-seat shots restored. Keeping `.seatList` scroll as the 6-seat fallback.

QA rerun: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/domains/setup` clean; `npx vitest --run src/domains/setup src/styles` 18 files / 166 tests passed; `npm run e2e:shell` 6/6, 0 findings. Shots re-read: `lobby-room__1366.png` (visible underlined rename inputs, labelled selects, all 4 seats + Start fit), `lobby-room__1920.png` (unchanged good), `lobby-room-6seats__1366.png` (temporary-tweak evidence, see 6).
