---
id: T-0536
title: Milty draft in the lobby - Slices / Factions / Positions tabs, order strip, bans, picks, live map, start
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

In a Milty lobby everyone sees the accepted slices, the faction pool and the map from the moment they join. Seats fill
as people join; the host can set seats to bots and presses "Start draft" once all six are filled. Then the order strip
on top shows the draft order and whose turn it is (ban round first when bans are on, then the snake). On your turn you
ban a faction, or pick a slice (Slices tab), a faction (Factions tab, through the faction preview window) or a position
(Positions tab, 1 = Speaker, or by clicking a home on the map). Taken things show who took them. The seat list shows
each seat's slice, faction and position; the map on the right fills in each seat's slice around its home as soon as
it has both slice and position. When the draft is complete the host starts the game as usual.

## Context

- Rules: `docs/rules/R44.md` §44.5d (T-0530) - start condition, ban round, snake, kinds, position -> home, host picks
  for an absent player, bots act at once.
- API (T-0534): lobby view `milty` (slices with values / features, factions, bans, picks, order, current turn, phase)
  and `miltyMap`; `POST /lobby/milty/start`, `/lobby/milty/ban`, `/lobby/milty/pick`. Lobby polling every 1 s
  (`frontend/src/domains/network/useLobby.ts:116-121`); sync model `frontend/src/domains/network/setupSync.ts`.
- Draft table ready for this: `frontend/src/domains/setup/room/DraftTable.tsx:1-35` (slots `orderStrip`, `seats`,
  `tabs`, `map`, `side`; "Milty adds Slices/Positions"), `frontend/src/domains/setup/room/LobbyRoom.tsx:284-410`
  (Factions tab `:329-357`, map `:358-373`), `SeatRow.tsx:5-6` (reserved slice field), `SeatBoard.tsx` (map, home
  corners `:18-25`, `onPickSeat`), `FactionBoard.tsx` + `factionBoard.ts` (tiles, taken marks), faction preview
  `frontend/src/domains/setup/preview/FactionPreviewModal.tsx` (`onPick`, `seatLabel`).
- Slice cards and mini map from T-0535: `frontend/src/domains/setup/creator/SliceCard.tsx`, `SliceMiniMap.tsx`
  (reuse, add a "taken by" state and a pick action). Tile art: `frontend/src/entities/lookup/systems.ts:9`.
- Start blockers today: `useLobbyRoom.ts` `computeStartBlockers` (`:118-140`) - add "draft not complete" for Milty.
- UI rules (AGENTS.md): reuse components; large chips; a choice on the map is a click on the map; `getByRole`.

## Steps

1. `+frontend/src/domains/setup/room/milty/miltyView.ts` - pure: from the lobby view + my seat -> phase label, order
   strip items (seat, label, colour, current, done), what I may do now (`ban` | `pick` kinds left | nothing), per slice
   / faction / position the taker, seat summaries; unit tests `+frontend/src/domains/setup/room/milty/miltyView.test.ts`.
2. `+frontend/src/domains/setup/room/milty/OrderStrip.tsx` - phase + order chips + "Your turn: ban a faction / pick a
   slice, faction or position" line; host "Start draft" button (disabled with the reason until 6 seats are filled).
3. `+frontend/src/domains/setup/room/milty/SlicesTab.tsx` (slice cards with pick when legal), `+PositionsTab.tsx` (six
   large chips, 1 = Speaker, taker shown). Factions tab reuses `FactionBoard` with the Milty pool: banned marked,
   taken marked, the preview window's action = "Ban" during the ban round and "Choose" in the snake.
4. `frontend/src/domains/setup/room/LobbyRoom.tsx` - for `lobbyType === "milty"`: order strip, tabs Slices / Factions /
   Positions, map = `SeatBoard` showing `miltyMap` tiles (extend it with an optional tile layer; home click = position
   pick when legal), seat rows show slice letter + faction + position; seat home position / faction / speaker controls
   hidden (the draft decides them); colour and name stay.
5. `frontend/src/domains/setup/room/SeatRow.tsx`, `SeatBoard.tsx`, `useLobbyRoom.ts` - the slice field, tile layer,
   Milty start blocker.
6. Tests: `frontend/src/domains/setup/room/LobbyRoom.test.tsx` (Milty: before start everyone sees slices / factions,
   Start draft disabled with an empty seat; guest on turn picks a slice -> POST pick; not on turn -> pick controls
   disabled; ban round shows "Ban"; positions tab marks Speaker; draft done -> Start game enabled for the host); e2e
   `+frontend/e2e/milty-draft.e2e.ts` - host creates a Milty lobby with 5 bots, generates, accepts, starts the draft,
   makes its three picks, starts the game, the board shows the drafted factions.

## Done when

- A Milty lobby can be played from accept to a started game in the browser, with bots and with a second human.
- Taken / banned items can't be chosen; the order strip always shows whose turn it is.
- Tests above green; `npm run e2e` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup e2e
npx vitest --run src/domains/setup
npm run e2e
```

## Out of scope

- Backend (T-0534), creator and preview (T-0535), visual design (T-0537).
- Undo, timers, colour draft, a bots-only lobby type.

## Result

Implemented the Milty draft in the lobby room (frontend only; the backend
from T-0534 needed nothing). Everything renders from the server lobby view
(`milty` / `miltyMap`, 1 s poll): no client-only draft state, so a refresh
or backend restart mid-draft re-renders the exact draft, and a seat changing
occupant keeps its picks (picks are keyed by seat on the server). Bot turns
chain server-side after start/ban/pick; the strip just advances.

### What the player sees (Milty lobbies only; Random lobbies unchanged)

- **Order strip** (`milty/OrderStrip.tsx`): phase label + turn line ("Your
  turn: ban a faction" / "pick a slice, a faction or a position" / "for seat
  3 (…)" for the host / "Waiting for seat N (name) …"), the ban-then-snake
  sequence as chips (done/current/next, `aria-current`), and before the
  start the six seats as filled/empty chips. The host's **Start draft**
  button sits under it, disabled until all 6 seats are filled, with the
  reason spelled out ("Seats 2, 3, … need a player or a bot …").
- **Slices tab** (`milty/SlicesTab.tsx`): the creator's `SliceCard` (T-0535,
  extended with a taken-by badge and a pick action). Taken slices name
  their taker and cannot be picked again; picks are live only on the acting
  seat's turn, with a hint line explaining why not.
- **Factions tab**: `FactionBoard` over the draft pool only. Banned factions
  are marked "Banned by seat N (name)"; drafted ones "Taken by seat N". The
  preview window's action reads **Ban faction** in the ban round and
  **Choose for seat N** in the snake; there is no Random sentinel.
- **Positions tab** (`milty/PositionsTab.tsx`): six large chips, position 1
  marked "(Speaker)", takers named. Picking by clicking the home corner on
  the map does the same thing.
- **Map**: `SeatBoard` gained an optional tile layer — drafted slice tiles
  drawn on their ring cells from `miltyMap` as picks land; homes show the
  drafted faction's icon and the position-1 holder's crown.
- **Seat rows**: slice letter + faction + position per seat, a "Turn" badge
  on the acting seat, position chip read-only; colour/name stay editable,
  bot/order controls lock once the draft starts. Speaker/home/faction slot
  controls are hidden (the draft decides them).
- **Start**: `computeStartBlockers` gained the Milty phase — "The Milty
  draft is not complete yet" until the server says `done` (slot faction/
  tech/speaker validation skipped meanwhile); then Start game works as
  usual and the game is built from the draft.
- Before the host accepts, a guest sees only "Waiting for the host to accept
  the Milty draft" — no slices, factions or pick controls leak from the
  host-only preview. Actions go through `milty/useMiltyActions.ts`
  (start/ban/pick) with a synchronous in-flight lock, so double clicks and
  StrictMode double events fire exactly one request.

### Changed files

- New: `frontend/src/domains/setup/room/milty/{miltyView.ts,
  miltyView.test.ts, useMiltyActions.ts, OrderStrip.tsx, SlicesTab.tsx,
  PositionsTab.tsx, MiltyDraft.module.css}`, `frontend/e2e/milty-draft.e2e.ts`.
- Ticket scope: `room/LobbyRoom.tsx` (Milty tabs/order strip/map/seat rows),
  `room/SeatRow.tsx` (reserved slice field filled), `room/SeatBoard.tsx` +
  `.module.css` (tile layer), `room/useLobbyRoom.ts` (Milty start blocker),
  `room/FactionBoard.tsx` + `factionBoard.ts` (pool bans/taken marks),
  `room/LobbyRoom.test.tsx` (8 Milty cases).
- Small neighbours (strictly necessary, listed): `creator/SliceCard.tsx` +
  `creator/MiltyPreview.module.css` (taken-by state + pick action on the
  reused card), `preview/FactionPreviewModal.tsx` (optional `pickLabel` so
  the ban round reads "Ban faction"; default unchanged), `room/SettingsColumn.tsx`
  (hide the "Random factions" quick action in Milty lobbies),
  `room/SeatBoard.test.tsx` + `room/useLobbyRoom.test.ts` (tests for the
  changed modules). The parallel session's `src/core/hooks/factions/firmament.py`
  and lore files were not touched.

### QA (all in `frontend/`)

```bash
npx tsc --noEmit -p tsconfig.app.json   # clean
npx eslint src/domains/setup e2e        # clean
npx vitest --run src/domains/setup      # 213 passed; 1 failed = the known
                                        # FactionPreview.test.tsx hacan-lore
                                        # failure from the parallel session
npm run e2e                             # 13 passed (incl. milty-draft)
```

Coverage: waiting state (slices/factions public, Start draft disabled with
reason), guest sees nothing before acceptance, guest on turn picks a slice
(double click = one POST), not-on-turn controls disabled with the strip
naming the acting seat, host picks for any seat, ban round marks banned
factions and the preview action is "Ban faction", positions tab marks the
Speaker holder, draft done enables Start game; e2e drives a full 6-seat
draft (host + 5 bots, bot turns with no UI interaction) to a started game
whose six factions are distinct. Two e2e findings fixed along the way: the
spec waits for the *server* draft to confirm each bot seat (Start draft
enables from the local store before the patch flushes — the endpoint then
422s), and clears a previous spec's started-lock (open-reset + close)
because the stateless preview generate refuses 409 while a game is started.

### Anti-vacuity

- Disabled the turn gate in `deriveMiltyModel` (`canAct = false && …` in
  `milty/miltyView.ts`, edited only that hunk): `npx vitest --run
  src/domains/setup/room/LobbyRoom.test.tsx -t milty` FAILED 4 tests,
  including `milty: a guest on turn picks a slice once` at
  `LobbyRoom.test.tsx:968` (`findByText(/Your turn: pick a slice…/)` never
  appears). Restored → `LobbyRoom.test.tsx` + `milty/` green again
  (54 passed).

### Open questions

None. Note for T-0537 (visual pass): all new styling is structural tokens in
`milty/MiltyDraft.module.css` plus the `takenBadge` in `MiltyPreview.module.css`.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (blocker, 3 should-fixes, both nits).

**BLOCKER — phantom ban chips.** `deriveMiltyModel` now reads
`bansEnabled` (`bansOn = bansEnabled || phase === "banning" || banned count
> 0`): with bans off the strip emits zero ban items (snake indices shift
accordingly); with bans on exactly one ban item per seat leads the snake.
Tests: the picking test now asserts no ban items and exactly 18 items with
bans off; a new test asserts 6 ban items (done/current/next mid-round)
ahead of the 24-item sequence with bans on.

**SHOULD-FIX 1 — map corners keyed by real seat.** `SeatBoard` gained a
`milty` prop: `occupantsByCorner[corner]` is the real lobby seat index into
the (unfiltered, seat-ordered) `slots`, and speaker/active comparisons use
that index. `LobbyRoom` no longer filters slots to position holders.
SeatBoard test: mid-draft with positions 1→seat 3 and 3→seat 1 taken out of
order, the crown/`♛` sits on home 301 naming seat 3, position 3 names
seat 1 and carries the active ring (aria-pressed), and no Random titles
appear.

**SHOULD-FIX 2 — map position picking.** In Milty mode corners are draft
positions: a free corner is an enabled "Pick position N" button only for
the acting seat (host: the acting seat); taken or off-turn corners are
disabled with the reason in the label/title ("taken by seat N (name)" /
"free — positions are picked on the acting seat's turn"); the click handler
also re-checks `positionTaker` before POSTing. LobbyRoom test clicks a free
home corner and asserts one `pick {kind:"position", value:2, seat:1}` POST
with the taken corners disabled; the e2e now picks positions by clicking
the map first.

**SHOULD-FIX 3 — starting tech after a Milty faction pick.** `FactionBoard`
accepts `startingTechSeatIndex`: the seat that drafted a tech-choosing
faction (owner, or any such seat for the host — computed in `LobbyRoom`
with the same deferred-tech gate as Random) sees the identical
starting-tech chooser in its preview regardless of whose draft turn it is,
written through the same `onStartingTech` → `room.updateSeat` handler.
LobbyRoom test: guest seat 2 reopened her drafted Winnu plate off-turn and
picked Antimass Deflectors into the store.

**NITs.** (a) E2E now asserts the final map: every seat's slice tiles sit
at its home's five `SLICE_POSITIONS` in the server map string, the
position-1 corner carries the crown, and the host slice's tiles render on
their cells; a second scenario creates the lobby with bans on, bans from
the preview ("Ban faction"), checks the six "Banned by seat" badges, and
completes the draft to a started game. (b) "Start draft" enablement derives
from the server lobby view's draft slots/owners when present (local store
only as the pre-poll fallback) — LobbyRoom test: store says all bots,
server draft says none, button stays disabled with the reason.

QA (attempt 2, in `frontend/`):

```bash
npx tsc --noEmit -p tsconfig.app.json   # clean
npx eslint src/domains/setup e2e        # clean
npx vitest --run src/domains/setup      # 218 passed; 1 failed = the known
                                        # parallel-session FactionPreview
                                        # hacan-lore failure (ignored per brief)
npm run e2e                             # both milty specs pass; full run
                                        # 13 passed + network-game hand test
                                        # timed out under parallel machine load
                                        # (1.7m vs 41s in attempt 1) — rerun
                                        # standalone: passed. Load flake, the
                                        # Random path is untouched semantically.
```

Anti-vacuity (attempt 2): forcing `bansOn = true` in `deriveMiltyModel`
failed `picking: the snake strip marks done prefix and current pick`
(the no-ban-items assertion); restored → `miltyView.test.ts` green (14
passed) and the full room set green (62 passed).

Changed by attempt 2 (same scope + neighbours): `milty/miltyView.ts` +
test, `SeatBoard.tsx` + test, `LobbyRoom.tsx` + test, `FactionBoard.tsx`,
`e2e/milty-draft.e2e.ts` (map-click picks, final-map asserts, ban scenario).

### Attempt 3

User decision 2026-12-14: starting technology is chosen in-game, not in the lobby draft (future ticket); the Milty chooser from Attempt 2 was removed.

This overrides the reviewer's starting-tech should-fix (and the per-seat
predicate briefly implemented against it): choosing the starting technology
does not belong in the faction draft at all, so there is no Milty chooser
in any seat, for guest or host. Removed: `startingTechSeatIndex` /
`miltyTechSeatIndex` and the predicate that replaced it, plus the
Milty-only `showStartingTech` path — `showStartingTech` is back to the
pre-T-0536 Random condition (`canPickPreview` + own drafted faction), and
`LobbyRoom`'s Milty `FactionBoard` now passes
`stayOpenForStartingTech={false}`, so after a Milty faction pick the
preview closes like any other pick instead of being held open for a tech
choice. The Random-lobby chooser (stay-open preview, tech picks, blockers)
is exactly as before T-0536 — its Winnu/Argent tests pass unchanged.

Tests: the two Milty chooser tests (guest-own-seat, host-every-seat) are
removed and replaced by: picking Winnu in a Milty draft on turn shows no
"Pick …" chooser button, closes the preview, POSTs the faction pick once
and leaves `startingTech` empty; and reopening a drafted Winnu seat plate
shows a preview-only dialog with no chooser and no pick bar.

QA (attempt 3, in `frontend/`):

```bash
npx tsc --noEmit -p tsconfig.app.json   # clean
npx eslint src/domains/setup e2e        # clean
npx vitest --run src/domains/setup      # 219 passed; 1 failed = the known
                                        # parallel-session FactionPreview
                                        # hacan-lore failure (ignored per brief)
npm run e2e -- milty-draft              # 2 passed (no-bans + ban scenarios)
```

Anti-vacuity (attempt 3): dropping the `stayOpenForStartingTech={false}`
pass in `LobbyRoom` (back to the Random default) failed
`milty: picking a tech-choosing faction closes the preview with NO
starting-tech chooser` at `LobbyRoom.test.tsx:1180` (the dialog stayed
open: `expected <div data-open …> to be null`). Restored → both new tests
green.

Changed by attempt 3 (same scope): `room/LobbyRoom.tsx`,
`room/FactionBoard.tsx`, `room/LobbyRoom.test.tsx`.
