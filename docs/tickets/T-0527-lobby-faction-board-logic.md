---
id: T-0527
title: Lobby as a draft table - seats left, tabbed centre (Factions board), fixed map right; preview -> pick
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The lobby becomes a draft table that the Milty draft (next block) can fill without another rebuild. Left: a narrow
seat list where each seat shows what it has chosen so far (colour, faction, map position, speaker mark; later slice).
Centre: tabs - today only "Factions", a board of portrait tiles of every faction available for this game; Milty will
add "Slices" and "Positions". Right: a fixed, large map preview (the existing seat board) that shows the chosen map,
the seats' home positions and the speaker; settings and chat sit in tabs under it. Top: a slot for the pick-order
strip (empty and hidden in Standard). Clicking a faction tile opens the big preview window (T-0525/T-0526) where the
player chooses it for the active seat: a guest always for their own seat, the host for the seat selected in the seat
list (own seat by default; bots too). Taken factions show who took them and cannot be chosen again. With draw two
live, the board shows only the active seat's two dealt offers. The old picker modal is removed.

## Context

- User decisions 2026-12-14: lobby + preview now, Milty draft next block; draft-table layout = tabs in the centre +
  fixed map on the right + pick-order strip on top; seats as a narrow list on the left with each seat's picks;
  settings and chat under the map.
- Milty draft shape (for slot names only - no draft rules in this ticket): each player, in snake order, picks one
  faction, one slice and one table position (position 1 = speaker). Source of the rules will be written into
  `docs/rules/` in the Milty block before any draft code.
- Lobby today: `frontend/src/domains/setup/room/LobbyRoom.tsx:248-326` (three columns; `SeatRow onOpenFaction`
  `:276`; `<FactionPickerModal>` `:317-326`); seat faction plate button `SeatRow.tsx:161-166`
  (`aria-label="Faction for seat N: ..."`, disabled when `!seat.canEdit`).
- Map preview today lives inside settings: `frontend/src/domains/setup/room/SettingsColumn.tsx:388-399`
  (`<SeatBoard slots activeIndex onPickSeat={(seat) => room.pickSeatPosition(...)} seatFactions factionName>` + hint
  "click a seat to move your home position there"); map mode choice `:104-121,330-387`; speaker chips `:192-210`
  (`room.setSpeakerIndex`). `SeatBoard.tsx` is the component to move to the right column (it becomes the Milty
  "Positions" target later).
- Room hook: `frontend/src/domains/setup/room/useLobbyRoom.ts` - `LobbySeat` (`:36-52`, `offers` per seat),
  `pickFaction(index, factionId) => boolean` (`:219`), `rollRandomFactions` (`:224`), `factionPool` (`:246`),
  `offers` (`:260`), `applyBotOfferPicks` (`:82-97`), `computeStartBlockers` (`:118-140`), `pickSeatPosition`,
  `setSpeakerIndex`.
- Old picker pieces to move/reuse: `groupByExpansion` (`FactionPickerModal.tsx:155-161`), `cardSummary` (`:43-60`),
  complexity pips (`:34-41`), `CardPortrait` with `onError` fallback (`:63-84`), the Random behaviour (`:268`).
- Preview window: `frontend/src/domains/setup/preview/FactionPreviewModal.tsx` (T-0525): `order`, `takenBy`,
  `onPick`, `seatLabel`, `onNavigate`.
- T-0511 (lobby secret offers, before this ticket) may change how `offers` reach the client - read its result first.
- Tests to rewrite: `frontend/src/domains/setup/room/LobbyRoom.test.tsx:178-223` (guest only own seat, pick Sol,
  draw-two two offers); e2e: `frontend/e2e/fixtures.ts:96-107` (`startSoloGame`), `frontend/e2e/network-game.e2e.ts:52-62`.
- UI rules (AGENTS.md "Frontend conventions"): reuse components, big clickable chips for unavoidable lists,
  `getByRole` queries; planets/systems only via the map.

## Steps

1. `+frontend/src/domains/setup/room/DraftTable.tsx` (+ `+DraftTable.module.css`, structural grid only) - layout
   component with named slots `orderStrip?` (top, not rendered when absent), `seats` (left), `tabs: { id, label,
   content }[]` (centre, DS Tabs; tab list hidden when only one tab), `map` (right, top), `side` (right, under the
   map). Keyboard and ARIA from the DS Tabs.
2. `+frontend/src/domains/setup/room/factionBoard.ts` - pure: `buildFactionBoard({ factions, seats, activeSeat,
   drawTwo, offers, filter })` -> `{ groups: { expansion, tiles: { id, name, taken: { seatIndex, label, colour } | null,
   complexity, summary }[] }[], order: string[] }`; draw two live -> only the active seat's offers; filter by text and
   expansion. Unit tests in `+frontend/src/domains/setup/room/factionBoard.test.ts`.
3. `+frontend/src/domains/setup/room/FactionBoard.tsx` (+ `+FactionBoard.module.css`, structural only) - header
   "Choosing for: <seat label>", search + expansion filter chips (hidden with draw two), "Random faction" button (old
   Random behaviour), tiles as buttons named `<faction name>` (+ ", taken by <seat>") that open `FactionPreviewModal`
   with `onPick` bound to the active seat; preview-only (no `onPick`) when the viewer cannot edit the active seat.
4. `frontend/src/domains/setup/room/SeatRow.tsx` - compact row for the left list: seat colour, name, control
   (human/bot), faction plate (keeps `aria-label="Faction for seat N: ..."`), map position number, speaker mark, an
   empty "slice" field reserved for Milty (not rendered in Standard). Clicking a row (host) or the plate selects that
   seat as active; the plate opens the preview of its faction when set.
5. `frontend/src/domains/setup/room/SettingsColumn.tsx` - remove the map preview block (`:388-399`) from settings; the
   map mode choice and speaker chips stay in settings.
6. `frontend/src/domains/setup/room/LobbyRoom.tsx` - render `DraftTable`: `seats` = seat list + Start button,
   `tabs` = `[{ id: "factions", label: "Factions", content: <FactionBoard/> }]`, `map` = `SeatBoard` (same props as
   before, active index = active seat for the host, own seat for a guest), `side` = settings / chat tabs. Active seat
   state lives here. Keep start blockers and the existing under-1100 px fallback working (tabs Board / Seats / Map /
   Settings / Chat).
7. Remove `frontend/src/domains/setup/room/FactionPickerModal.tsx` and `.module.css` after moving the reused helpers.
8. Tests: `LobbyRoom.test.tsx` - guest picks own seat via tile -> preview -> `Choose for seat 2`; guest cannot pick for
   another seat; host selects a bot seat and picks for it; taken tile shows "Taken by"; draw two shows two tiles;
   Random; map preview still moves the home position; seat row shows faction + position + speaker.
   `+frontend/src/domains/setup/room/DraftTable.test.tsx` - one tab hides the tab list, two tabs switch, order strip
   only when given. `frontend/e2e/fixtures.ts` `startSoloGame` and `frontend/e2e/network-game.e2e.ts:52-62` use the
   board (tile -> dialog `Faction for seat N` -> `Choose for seat N`).

## Done when

- The lobby shows seats left, the faction board in the centre, the map with positions/speaker on the right, settings
  and chat under the map; every faction opens full screen; picking works for own seat (guest) and any seat (host);
  taken factions are marked; draw two shows only the dealt pair.
- `DraftTable` accepts more centre tabs and an order strip without changes (proved by its test).
- `FactionPickerModal` no longer exists; no import left.
- Tests above green; `npm run e2e` solo + network flows green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup e2e/fixtures.ts e2e/network-game.e2e.ts
npx vitest --run src/domains/setup
npm run e2e
```

## Out of scope

- Visual design of the table, board and columns (T-0528); preview window look (T-0526).
- Milty draft rules, slices, snake order, position draft (next block, rules first).
- Backend and `FactionPoolModal` behaviour.

## Result

Lobby is now a draft table: seats left (each seat's picks, Start under them), tabbed centre with the
Factions board (one tab today, tab list hidden), fixed `SeatBoard` map on the right with settings/chat
tabs under it, pick-order strip slot on top (absent in Standard, not rendered). Tile click opens
`FactionPreviewModal` → `Choose for seat N`; the old `FactionPickerModal` is deleted.

Changed files:

- `frontend/src/domains/setup/room/DraftTable.tsx` + `.module.css` (new): grid with slots `orderStrip?`,
  `seats`, `tabs[]` (DS Tabs, list hidden with one tab), `map`, `side`; narrow layout stacks so
  LobbyRoom can show one slot at a time.
- `frontend/src/domains/setup/room/factionBoard.ts` (new): pure `buildFactionBoard` — expansion groups,
  collapsed variant families at the representative slot, taken-by another seat (family aware, active
  seat excluded), complexity pips + card summary (moved from the old picker), draw-two live → only the
  active seat's projected offers, text/expansion filters, preview `order`.
- `frontend/src/domains/setup/room/FactionBoard.tsx` + `.module.css` (new): "Choosing for: seat N"
  header, search + expansion chips and "Random faction" (hidden with a live deal), portrait tiles
  named `<name>` / `<name>, taken by seat N` opening the preview bound to the preview seat;
  preview-only when that seat is not editable. Preview state is lifted to LobbyRoom so seat plates
  open the same modal.
- `frontend/src/domains/setup/room/SeatRow.tsx` (+ `.module.css`): compact row — colour, name/control,
  faction plate (same aria-label; disabled only when not editable and no faction to preview), map
  position chip, Speaker badge from `settings.speakerIndex`; row click (host) or plate selects the
  active seat; plate opens the preview when a faction is set. Slice field reserved in a comment only.
- `frontend/src/domains/setup/room/SettingsColumn.tsx` (+ `.module.css`): map preview block removed;
  map mode choice and speaker chips stay.
- `frontend/src/domains/setup/room/LobbyRoom.tsx` (+ `.module.css`): renders `DraftTable` (seats slot =
  seat list + Start/blockers, centre = Factions tab, map slot = `SeatBoard` with active index = active
  seat for host / own seat for guest, side = Settings/Chat tabs); active-seat state here; under-1100 px
  fallback kept as Board / Seats / Map / Settings / Chat (Settings/Chat also drive the side tabs).
- Deleted: `frontend/src/domains/setup/room/FactionPickerModal.tsx` + `.module.css` (no import left;
  only a provenance comment in `FactionBoard.module.css` mentions the name).
- Tests: `frontend/src/domains/setup/room/LobbyRoom.test.tsx` (rewritten picker cases + guest-own,
  guest-cannot-pick-for-another, host-selects-bot, taken, draw-two tiles, Random, map moves home,
  row faction/position/speaker), `+DraftTable.test.tsx`, `+factionBoard.test.ts`.
- `frontend/e2e/fixtures.ts` (`startSoloGame`) and `frontend/e2e/network-game.e2e.ts`: tile → dialog
  `Faction for seat N` → `Choose for seat N`.

Notes:

- Windows case collision: `FactionBoard.tsx` vs `factionBoard.ts` — LobbyRoom imports the component
  with an explicit `./FactionBoard.tsx` extension, otherwise TS resolves it to the pure module.
- Draw two with no known offer for the active seat (no deal yet, or another seat's offers hidden by
  the T-0511 projection) falls back to the full catalogue, matching the old picker's per-seat
  behaviour; a guest's active seat is always their own, so their dealt pair is what shows.
- The old picker's in-preview starting-tech choice drops with the modal (T-0525's preview has no such
  input; the ticket steps do not carry it over) — flag if it must survive somewhere.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — clean (exit 0, no errors anywhere, designer areas included).
- `npx eslint src/domains/setup e2e/fixtures.ts e2e/network-game.e2e.ts` — clean (exit 0).
- `npx vitest --run src/domains/setup src/styles/minFontSize.test.ts` — 13 files, 143 tests, all passed.
- e2e run pending (orchestrator) — `npm run e2e` not run here (designer holds :8100/:5273).

### Anti-vacuity

Temporarily disabled the tile click (`onClick={() => undefined}` in `FactionBoard.tsx`, edit-tool only,
then restored) and ran `npx vitest --run src/domains/setup/room/LobbyRoom.test.tsx`: 6 tests failed —
"a faction tile opens the preview…", "a guest picks for their own seat via tile → preview → Choose
for seat 2" (`Unable to find an accessible element with the role "dialog" and name /Faction for seat 2/`),
"a guest cannot pick for another seat…", "the host selects a bot seat and picks for it", "a taken tile
shows who took it…", "draw two shows only the active seat's two dealt offers as tiles" (25 passed).
Restored; `LobbyRoom.test.tsx` + `DraftTable.test.tsx` + `factionBoard.test.ts` green again (43 passed).

Open questions:

- `frontend/e2e/audit/shell.audit.ts:374` still clicks the seat plate expecting the old picker dialog —
  outside this ticket's owns list; needs the same tile→dialog rewrite (or it will no longer open a dialog).
- e2e pending the orchestrator run (see QA above).

### Attempt 2

Reviewer CHANGES_REQUESTED addressed:

1. **BLOCKER starting tech restored.** `FactionPreviewModal`/`FactionPreview` gained a pass-through
   `startingTech` prop (9 lines each, policy-free) into `FactionSummary`'s existing
   `StartingTechChoice` — the old picker's exact UI and write path
   (`room.updateSeat(index, { startingTech })`, now `onStartingTech` threaded LobbyRoom → FactionBoard →
   modal). `FactionBoard` gates it like the old picker: previewed faction is the preview seat's own
   picked faction, seat editable, never for deferred factions (`hasDeferredStartingTech`). Picking a
   tech-choosing faction absorbs the modal's auto-close once, so the chooser is right there after
   "Choose for seat N"; reopening the seat's plate shows it again. Tests: Winnu (amount 1) — pick →
   chooser stays → 1 tech → blocker cleared, Start enabled; Argent (amount 2) — 1 tech still blocks
   ("choose exactly 2 starting technologies"), second via reopened plate clears it; deferred Keleres —
   no chooser, no blocker.
2. **`frontend/e2e/audit/shell.audit.ts` rewritten**: `openFactionPreview` clicks the Sol board tile →
   dialog `Faction for seat 1`. Screen id renamed `faction-picker` → `faction-preview`; a new
   `shot: "faction-picker"` field keeps screenshot/JSON file names stable (noted in code).
3. **NIT draw-two fallback**: `buildFactionBoard` now returns `previewOnly` — a live deal with no
   projected offers for the active seat shows the catalogue browsable but unpickable (preview-only
   modal, Random hidden, hint text); pre-deal behaviour unchanged. `factionBoard.test.ts` fallback
   cases updated (+ pre-deal and dealt-seat cases), plus a LobbyRoom integration test.
4. **NIT portrait dedup**: new shared `room/FactionThumb.tsx` (candidate-chain walk + optional symbol
   overlay) used by both `SeatRow` plates and `FactionBoard` tiles; both local copies deleted.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — clean (exit 0).
- `npx eslint src/domains/setup e2e/fixtures.ts e2e/network-game.e2e.ts e2e/audit/shell.audit.ts` — clean (exit 0).
- `npx vitest --run src/domains/setup src/styles/minFontSize.test.ts` — 13 files, 149 tests, all passed.
- Playwright not run (ports busy, per instructions); e2e run pending (orchestrator).

#### Anti-vacuity

Edit-tool-only reverts, each restored afterwards:

- `modalStartingTech = undefined` in `FactionBoard.tsx` → Winnu and Argent tests fail
  (`Unable to find an accessible element with the role "button" and name "Pick Antimass Deflectors"`).
  Restored → green.
- Removed `!board.previewOnly` from `canPickPreview` → "with a live draw-two deal, another seat's
  board is preview-only for the host" fails (dialog becomes picking mode). Restored → green.
- Removed the deferred exclusion from `showStartingTech` → deferred test stayed green: `FactionSummary`
  itself already suppresses the chooser for deferred factions (its deferred-notice branch wins over
  the tech-choice branch, pre-existing). The test pins the combined invariant (our gate mirrors the
  old picker's condition as defence in depth); the Winnu/Argent tests are the ones that fail on
  attempt-1 code.

### Attempt 3

Full `npm run e2e` was red (10 failed / 2 passed) on attempt-2 code. Root cause of the cascade: the
lobby board mounted `FactionPreviewModal` closed with `factionId=""`; the preview's accent probe
(`useFactionAccent` in `FactionBackdrop.tsx:273`) then requested `/static/factions/.png` → HTTP 404 →
the fixtures console-error guard failed every spec driving the lobby.

Fixes:

- `FactionBoard` mounts the preview modal only while a preview is open (`previewFactionId !== null`),
  so no hook ever runs with an empty faction id from the lobby.
- `FactionThumb` never builds art for `""` or the `__random__` sentinel (no portrait candidate, no
  symbol icon) — callers render their random/placeholder art. New `room/FactionThumb.test.tsx` pins
  both ids (no `<img>`) plus a real-faction positive control.
- `e2e/solo-game.e2e.ts` manual-setup test: `test.setTimeout(180_000)` (board-rotation precedent).
  It measured 57 s warm and exceeded the 60 s default cold in the full run; all steps themselves pass.
- pre-existing T-0518 e2e selectors fixed (specs only): `network-game.e2e.ts` and
  `training-game.e2e.ts` now select the strategy-card button inside the "Strategy cards" list and its
  `data-picked` attribute (T-0518 moved both onto the inner button). The network pick loop's final
  poll also accepts the phase advancing (picker unmounted, no Take button) as proof the fourth pick
  landed, and the guest-join seat assertions got a 20 s timeout (flaked once at the 5 s default).

e2e summary (this attempt, stable backend on :8100/:5273):

- `npm run e2e` (full suite): **12 passed** (final run, after the T-0518 selector fixes above;
  an earlier run in this attempt was 10 passed / 2 failed on those same two specs).
- `npm run e2e:shell`: **6/6 passed**, including the renamed `faction-preview` screen (shot files
  stable via `shot: "faction-picker"`).

Pre-existing failures (now fixed in the specs — evidence that they were not T-0527's):

- `training-game.e2e.ts:13` and `network-game.e2e.ts` (host-hand test) failed waiting for
  `data-picked="true"` on strategy-card `listitem`s. Commit `1de2644e` (T-0518, after T-0474) wrapped
  `StrategyCardButton` in a bare `<li>`, moving `data-picked` onto the inner button
  (`StrategyCardPicker.tsx:566`); the specs' listitem selectors therefore never saw a pick (the picks
  themselves succeeded engine-side — screenshots show the cards taken). Verified by stashing this
  ticket's whole diff (`git stash -u`, tree otherwise clean) and rerunning both specs at HEAD:
  both failed the same way (network hand test at HEAD line 210 vs 206 with this diff). The spec
  selectors now target the inner button (see Fixes), and the full suite is green.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — clean (exit 0).
- `npx eslint src/domains/setup e2e` — clean (exit 0).
- `npx vitest --run src/domains/setup src/styles/minFontSize.test.ts` — 14 files, 152 tests, all passed.
- `npm run e2e` — 12 passed (final full run after the T-0518 selector fixes; the 2 pre-existing
  failures above were reproduced at HEAD with this diff stashed, then fixed in the specs).
- `npm run e2e:shell` — 6/6 passed.

#### Anti-vacuity

`hasArt` forced to `true` in `FactionThumb.tsx` (edit-tool only, restored verbatim afterwards):
`FactionThumb.test.tsx` fails both new cases — "renders no image and no symbol for an empty faction
id" and "…for the random-faction sentinel" (`expected <img alt class="thumb" …>`). Restored → green
(38 passed incl. LobbyRoom). The modal-mount change is covered by the e2e runs above (console guard
red before, green after for every lobby-driving spec).

shell audit lobby wait fixed after review: `e2e/audit/shell.audit.ts` no longer waits for the removed
`main` "Players around the table" landmark — it waits for the draft-table landmarks (Seats aside,
Draft board region, "Choosing for: seat 1" heading), re-selects seat 1 via its plate before opening
the preview (adding bots had left seat 4 active), and a harness error now fails the run instead of
passing green over the wrong screen (findings stay non-failing). `npm run e2e:shell`: 6/6 passed,
every sidecar `harness_error: null`, and `faction-picker__1920.png` shows the open preview dialog
("CHOOSE FOR SEAT 1").
