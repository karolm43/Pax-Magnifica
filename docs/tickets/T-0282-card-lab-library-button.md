---
id: T-0282
title: Card lab frontend - "Try it" on a card in the Components library opens the game at that card's moment
status: done
owner: builder
scope: frontend
created: 2026-12-09
---

## Goal

In the Components library every card that has a lab save shows a "Try it" button. One click loads the game at the
moment the card is usable and opens the game screen as the seat that must act, so the user plays just that card
and sees the result. Cards without a lab save show no button (a quiet "no scenario yet" hint), which also tells
us which cards still lack a flow test.

## Context

- Backend: T-0281 (`GET /lab`, `POST /lab/load` returning `{seat, content}`), via the `/bot` dev proxy
  (`frontend/vite.config.ts:63-71`).
- Library: modal on the start screen (`frontend/src/pages/StartScreen.tsx:146,294,348-351`), component
  `frontend/src/domains/library/ComponentsLibrary.tsx:408`, deck section renders
  `<CardPoolBrowser groups={visible} />` with no actions at `:257`.
- Per-card action slot already exists and is unused here: `frontend/src/domains/cards/components/CardPoolBrowser/CardPoolBrowser.tsx:32`
  (`renderActions?: (entry) => ReactNode`), rendered at `:92-94`. Reference use:
  `frontend/src/domains/cards/components/DeckInspector/DeckInspector.tsx:100-110`.
- Load + open the game as a seat: copy how `frontend/e2e/audit/windows.audit.ts:759-771` loads a save and opens
  `/game`, and find how the client chooses its seat after a load (read the code, write the answer in `## Result`).
- Map an entry to its component key `"<category>:<id>"` the same way the library already identifies cards.
- Reuse the design-system button (`frontend/src/ds/`); no new styling. PAX: when the lab save is `content: pax`,
  the game must open in PAX (the loaded state carries it - verify).

## Steps

1. `+frontend/src/domains/library/labApi.ts` - `fetchLabIndex()`, `loadLab(componentKey)`; index fetched once
   when the library opens, failure = no buttons (log, no error UI).
2. `frontend/src/domains/library/ComponentsLibrary.tsx` - pass `renderActions` to `CardPoolBrowser` for deck
   sections and faction sections where the card rows are rendered: a "Try it" button when the key is in the
   index, else a small muted "no scenario yet" text.
3. On click: `loadLab`, close the library, navigate to `/game` as the returned seat.
4. `+frontend/src/domains/library/labApi.test.ts` and a test in the library folder (`getByRole("button",
   { name: /try it/i })`): button present only for indexed keys; click calls load and navigates.

## Done when

- With `fuzz_reports/lab` built, opening the library shows "Try it" on cards with a scenario; one click lands in
  the game with the card usable for the active seat.
- Without a lab folder the library looks exactly as today.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/library src/domains/cards/components/CardPoolBrowser
npx vitest --run src/domains/library src/domains/cards
```

## Out of scope

- Backend (T-0281). Visual polish of the button beyond the design-system default. A "back to library" return
  path from the game.

## Result

### Files

- `+frontend/src/domains/library/labApi.ts` — `fetchLabIndex()` (`GET /bot/lab`),
  `loadLab(componentKey, index = 0)` (`POST /bot/lab/load`, the server's own message on 404/409/403 via
  `throwResponseError`), `labGameUrl(seat)` / `openLabGame(seat, navigate?)` (full document navigation to
  `/game?seat=…`; `navigate` is injectable, default `window.location.assign`, the same pattern as
  `startTrainingGame`). Types `LabEntry` / `LabIndex` / `LabLoaded` mirror the router.
- `frontend/src/domains/library/ComponentsLibrary.tsx` — `useLabIndex()` fetches the index once per open and
  logs a failure (no error UI); `DECK_CATEGORY` maps each deck to its registry category
  (`action_cards`, `agendas`, `public_objectives`, `secret_objectives`, `relics`, `explores`,
  `promissory_notes` — the values in `src/core/components.py` `ComponentCategory`); `DeckSection` passes
  `renderActions` to `CardPoolBrowser`: `<Button size="xs" variant="light" aria-label="Try it: <card>">`
  when `"<category>:<alias>"` is in the index, else a muted `Text` "No scenario yet". The click loads the save,
  closes the library, opens the table as the returned seat. No lab (missing folder, `{}`, or a failed request)
  draws no action row at all, so the library looks exactly as before.
- `+frontend/src/domains/library/labApi.test.ts` — index URL, load URL/method/body (and `index`), the 409
  message, the game URL (with and without a seat) and the injected navigation.
- `frontend/src/domains/library/ComponentsLibrary.test.tsx` — the module is mocked (`./labApi`): button only on
  indexed cards + hint on the rest, click → `loadLab("action_cards:fs1")`, close, `openLabGame("p1")`;
  empty index → no button, no hint; failed index → same, with the log and no error UI. The default mock never
  resolves, so unrelated tests do not update state after they end.
- `docs/tickets/T-0282-card-lab-library-button.md` (this file).

`CardPoolBrowser` needed no change: `renderActions` (`:32`, rendered at `:92-94`) already existed.

### How the client chooses its seat after a load (asked in `## Context`)

`frontend/src/api/actorIdentity.ts:23-36` reads `?seat=` **once, at boot** (`main.tsx:46`), stores it in
`sessionStorage` and in the module-level `actingSeat`, which `withActorHeader` (`:110-121`) sends as
`X-Actor-Id` on every `/bot` request. No route change re-reads the query and nothing calls `getActingSeat`, so
a client-side `navigate("/game")` would keep the previous seat. The library therefore navigates with a full
document load to `/game?seat=<seat>` (`labGameUrl`); an empty `seat` becomes `/game?seat=`, which clears a seat
remembered from an earlier session. On the backend `src/api/actor.py:34-47` turns that header into the actor
(local mode: header or trusted; network mode: token only), so the loaded save's seat is the one that acts.

PAX: verified that nothing extra is needed. The loaded save carries `GameState.decks.content_set`
(`src/core/game_state.py:475`); `web-data` publishes it as `cardPool.variants`
(`src/api/web_objectives.py:242-246`) and the game screen applies the matching variant payload from
`isPaxGame(data.cardPool)` (`frontend/src/api/usePlayerData.ts:49-76`). The lab only hands over the seat.

### QA

| Command (in `frontend/`) | Outcome |
| --- | --- |
| `npx tsc --noEmit -p tsconfig.app.json` | exit 0 (no output). A transient run while this ticket ran was red only outside it — T-0276's uncommitted `src/shared/ui/StrategyCardPicker/useStrategyPicker.ts(147)` (`TS6133 'advance'`, `TS2304 nextPhase`) and `src/api/useBoardEditor.ts(1247,5)`; a scoped program over this ticket's folder stayed clean meanwhile. |
| `npx eslint src/domains/library src/domains/cards/components/CardPoolBrowser` | exit 0, no output |
| `npx vitest --run src/domains/library src/domains/cards` | **8 files, 31 tests passed** (6.01 s); library 15 (labApi 6 + ComponentsLibrary 9), cards 16 |

Skipped: none. Backend QA not run (frontend-only change). No browser/e2e run: the dev server needed for the
real `/lab` round trip is not part of this QA block.

### Anti-vacuity

1. `renderActions={undefined}` in `DeckSection` (the wiring removed) →
   `ComponentsLibrary.test.tsx` 1 failed: "shows Try it only where a save exists…" —
   `Unable to find an accessible element with the role "button" and name /try it/i` at
   `ComponentsLibrary.test.tsx:322`. Restored → 9 passed.
2. `component_key` renamed to `key` in the `POST /lab/load` body (`labApi.ts`) → `labApi.test.ts` 2 failed:
   `expected '{"key":"abilities:ambush","index":0}' to be '{"component_key":"abilities:ambush","index":0}'`
   at `labApi.test.ts:59` (second at `:71`). Restored → 6 passed.
3. `hasLab` widened to `labIndex !== null` (so an empty index still draws the hint) →
   "changes nothing when the lab has no saves" failed: `Found multiple elements with the text: No scenario
   yet` at `ComponentsLibrary.test.tsx:346`. Restored → 9 passed.

### Open question (acceptance gap, not blocking the code)

The first bullet of `## Done when` ("With `fuzz_reports/lab` built … shows Try it on cards with a scenario")
is not reachable from this ticket's files: the built lab (`fuzz_reports/lab/index.json`, 217 keys) contains
only `abilities:`, `breakthroughs:`, `leaders:`, `promissory_notes:`, `technologies:` and `units:` keys. Those
components are drawn by `FactionSummary` (`frontend/src/domains/setup/FactionSummary.tsx:730-849`) as
`Ability` / `Tech` / `LeaderChip` / `FactionUnit` / `PromissoryNote` / `Breakthrough` chips, which have no action
slot, and `CardPoolBrowser` only draws deck rows. So today the button appears on a deck card only once the lab
gains a deck-card key (a flow scenario with `@covers("action_cards:…")`, `"agendas:…"`, …).

To make the literal acceptance true, one of these is needed: (a) the faction-detail component rows gain the
same action slot — files `frontend/src/domains/setup/FactionSummary.tsx` and
`frontend/src/domains/player/components/**`, outside this ticket's `## Steps` and `QUEUE.md` scope; or
(b) the lab build grows deck-card scenarios. This ticket delivers the library side of the feature (index fetch,
per-card button/hint, load + seat navigation); the event handler is exercised by the tests with a mocked index.


### Attempt 2 - review changes (CHANGES_REQUESTED)

**User decision (2026-12-09): the acceptance gap above is ACCEPTED as it is.** Faction components get their
own ticket later; this ticket stays library-only and does not widen scope.

**SHOULD_FIX - load errors were swallowed.** `LabAction` now reports the failure up to the window, which shows
the server's own message in the design-system `Alert` (`role="alert"`, `color="red"`, dismissable,
title "Cannot open that scenario") as the first child of the library content column - so 403 "Only the host can do
this.", 404 "No lab save for …", 409 "…disabled in a network game…" and 422 all reach the user. The library
stays open and the button is usable again; a new attempt clears the previous message. The index failure keeps
its documented behaviour (log only, no error UI). New tests: "shows the server's message when the save cannot be
loaded, and stays in the library" (409 text, no `openLabGame`, no `onClose`, button enabled) and "clears the
previous error when another card is tried".

**NIT - category from the entry.** `DECK_CATEGORY` is gone: `labComponentKey(entry)` builds
`"<category>:<alias>"` from `PoolEntry.paxCategory` (the same category `PaxCardMark` reads).
`genericPromissoryPool` was the only pool without it; `cardPoolBrowser.ts` gained just
`paxCategory: "promissory_notes" as const` (no visual change: `PaxCardMark` renders only when a variant entry
exists, and generic notes have none). `genericPromissoryPool.test.ts` asserts the field.

**NIT - hint noise.** The "No scenario yet" line now appears only in a deck that has at least one lab entry
(`deckCovered`, computed over the deck's full pool, not the search result); with today's faction-only lab every
deck card keeps its old look. New test: "shows the hint only in a deck the lab covers (a faction-only lab adds
no noise)".

### Attempt 2 - QA (in `frontend/`)

| Command | Outcome |
| --- | --- |
| `npx tsc --noEmit -p tsconfig.app.json` | exit 0 |
| `npx eslint src/domains/library src/domains/cards` | exit 0, no output |
| `npx vitest --run src/domains/library src/domains/cards` | **8 files, 34 tests passed** (9.99 s) |

Skipped: none. No backend QA (frontend-only).

### Attempt 2 - Anti-vacuity (new behaviours)

1. `onError(...)` in `LabAction`'s catch replaced by `console.warn(error)` (the old swallow) →
   `ComponentsLibrary.test.tsx` 2 failed: `Unable to find role="alert"` at `:394` ("shows the server's
   message…") and at `:416` ("clears the previous error…"). Restored → 12 passed.
2. `deckCovered` dropped from the guard (`Object.keys(labIndex).length === 0`) → "shows the hint only in a deck
   the lab covers" failed: `Found multiple elements with the text: No scenario yet` at
   `ComponentsLibrary.test.tsx:375`. Restored → 12 passed.
3. `paxCategory` removed from `genericPromissoryPool` → `genericPromissoryPool.test.ts` failed:
   `expected undefined to be 'promissory_notes'` at `:19`. Restored → the cards suite is green.
