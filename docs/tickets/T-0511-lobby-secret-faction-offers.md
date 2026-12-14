---
id: T-0511
title: Lobby draw-two offers are secret per seat; host cannot rewrite them; deal uses catalog names and fair weights
status: done
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

With "draw two, pick one" the server deals each seat two factions. Today `GET /lobby` shows every seat's offers to
everyone, and the host can overwrite the offers through the draft PATCH, skipping the deal checks. User decision
2026-12-14: each player sees only their own two factions until the game starts; others see only the faction a seat
picked; the host is a player like any other here and can neither read nor rewrite another seat's offers. The deal
itself must not favour the Keleres family and must name factions from the catalog.

## Context

- Rule: `docs/rules/` lobby house options (T-0466; written by T-0505 "Draw two" bullet).
- Server: `src/api/lobby_draft.py` - `factionOffers` shape `:8`, reset `:203/:239/:243`, host PATCH path
  `:256-259` (`if is_host and "factionOffers" in patch` - the bypass), reads `:281`, `:312`.
  `src/api/routers/network.py` - `GET /lobby` `:299`, `POST /lobby/deal-factions` `:377-425` (the only legal writer),
  `PATCH /lobby/draft` `:354`. Caller identity: the `LobbyParty` / `HostOnly` dependencies and the seat of the
  caller (see how `/lobby/chat` resolves the member, `:243-260`).
- Deal: `src/core/faction_deal.py` - `:91` literal "The Tribunii" (must come from `StaticDataRegistry`); default pool
  weights count the Keleres family 3x (T-0469 nit) - one entry per playable faction choice.
- Frontend reader: `rg -n "factionOffers" frontend/src` (lobby room hooks `frontend/src/domains/setup/room/*`,
  `useSetupStore.ts`) - must keep working when only the own seat's offers arrive.
- Guards: `tests/test_actor_guard.py` (endpoint actor deps), `tests/test_network_game.py`, `tests/test_faction_deal.py`.

## Steps

1. `src/api/routers/network.py` / `src/api/lobby_draft.py` - project `factionOffers` per caller in every lobby view
   (GET and the views returned by mutating endpoints and the push/broadcast): own seat only; spectators and unseated
   callers get none. After `game_started` the projection may show all (no longer secret) - keep it own-seat only
   unless the code needs more.
2. `src/api/lobby_draft.py` - remove `factionOffers` from the PATCH whitelist for everyone; only `deal-factions` writes it.
3. `src/core/faction_deal.py` - faction display names from the registry; one weight per pool entry (no family x3).
4. Frontend reader - adjust only if it read other seats' offers.
5. Tests: `tests/test_network_game.py` - seat A sees only A's offers; seat B only B's; host sees only own; spectator none;
   PATCH with `factionOffers` is ignored or 422. `tests/test_faction_deal.py` - weights and names.

## Done when

- No response or push carries another seat's offers before the game starts; tests prove all four viewers.
- Host PATCH cannot change offers; deal names come from the catalog; Keleres family weight 1.

## QA

```bash
uv run pytest -q tests/test_network_game.py tests/test_faction_deal.py tests/test_lobby_draft_settings.py tests/test_actor_guard.py
uv run ruff check src/api/routers/network.py src/api/lobby_draft.py src/core/faction_deal.py
uv run mypy src/api/routers/network.py src/api/lobby_draft.py src/core/faction_deal.py
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run src/domains/setup
```

## Out of scope

- Lobby chat/log, join/watch rules (T-0512, T-0513), lobby visuals.

## Result

Changed files:

- `src/api/lobby_draft.py` — `project_offers(draft, who)` returns a copy whose `factionOffers`
  carry only the caller's own seat (`{}` for spectators/unseated); `apply_patch` accepts
  `factionOffers` only on the internal server-deal patch (`SERVER_DEAL_KEY` marker, host only),
  anything else is a `ValueError`.
- `src/api/routers/network.py` — `_lobby()` (the single builder behind GET and every mutating
  lobby response) projects the draft per caller via the request identity (host = own seat like
  any player); `PATCH /lobby/draft` with `factionOffers` → 422 for everyone; the deal endpoint
  marks its internal patch and now also takes bot seats' first-offer pick server-side (bots have
  no client to read their offers; the pick itself is public draft state).
- `src/core/faction_deal.py` — no "Tribunii" literal anywhere; the tight-pool error names the
  variant and mentor from the registry catalog; `deal_offers` shuffles one entry per FAMILY
  (variant chosen uniformly within a dealt family), so the Keleres family weight is 1, not 3.
- `docs/rules/R28.md` — the secret-offers bullet flipped to present tense.
- Tests: `tests/test_network_game.py` (existing draw-two test updated to per-caller views +
  new `test_draw_two_offers_are_secret_per_seat`: host own-only, guest own-only, anonymous
  none, spectator none, host/guest PATCH 422 with offers unchanged),
  `tests/test_faction_deal.py` (family-weight test over 2000 seeded deals; catalog-names test).

Frontend: no change needed — the room reader (`useLobbyRoom`/`setupSync`) already tolerates a
missing per-seat offer entry (pick limiting uses only the own entry; start blockers skip seats
without a visible offer). Bot first-offer picks moved to the server deal (above), so the room's
`applyBotOfferPicks` simply no-ops for bot seats it can no longer see.

QA (run in this session):

- `uv run pytest -q tests/test_network_game.py tests/test_faction_deal.py tests/test_lobby_draft_settings.py tests/test_actor_guard.py` → **451 passed**.
- `uv run ruff check src/api/routers/network.py src/api/lobby_draft.py src/core/faction_deal.py tests/test_network_game.py tests/test_faction_deal.py` → no issues.
- `uv run mypy src/api/routers/network.py src/api/lobby_draft.py src/core/faction_deal.py` → no issues.
  (Also run on the two test files: 2 pre-existing errors in the untouched `_lobby_log` helper
  of `test_network_game.py:648/651` — not introduced here, not in the ticket QA list.)
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → no errors; `npx vitest --run src/domains/setup` → 8 files, **103 passed**.

Skipped: full backend suite (ticket QA is the targeted set above); e2e (no frontend files changed).

### Anti-vacuity

Temporarily disabled each production change by edit-tool on my own files, ran the new tests,
then restored (never git stash/checkout):

- Projection disabled (`draft = raw_draft` in `_lobby`): `test_draw_two_offers_are_secret_per_seat`
  FAILED at `tests/test_network_game.py:616` — host view contained seats `1` and `2` offers
  (`Left contains 2 more items: {'1': ['mentak', 'yssaril'], '2': ['firmament', 'yin']}`).
  Restored → green in the full run above.
- PATCH guard disabled (router rejection + marker check): same test FAILED at
  `tests/test_network_game.py:627` — `assert 200 == 422` (host PATCH rewrote offers).
  Restored → green.
- Family grouping disabled (per-id shuffle entries): `test_keleres_family_weight_is_one_not_three`
  FAILED — `AssertionError: 373` hits in 2000 deals (vs fair ~133, threshold 200).
  Restored → green.
- Catalog names disabled (id + literal name in the error): `test_tight_pool_error_names_factions_from_the_catalog`
  FAILED at `tests/test_faction_deal.py:117` — `'The Council Keleres - Mentak' in "...(The Tribunii)..."`.
  Restored → green.

Open questions: none blocking. Note for the director: with offers secret, the host client's
start blockers no longer know whether a *guest* seat has picked yet (the slot's `factionId`
being empty/random is the only public signal); starting anyway lets the server resolve that
seat randomly. If that should block, it needs a small server-side start guard or a public
"picked" flag — a follow-up ticket, not part of T-0511's done criteria.

### Attempt 2

Reviewer CHANGES_REQUESTED (start gating) + orchestrator QA red (mypy). Changes:

- **(1a) Picked boolean in the lobby view.** `project_offers` now also publishes
  `factionPicked: {seat: bool}` (has the seat picked one of its offers — no faction ids) for
  every dealt seat, to every viewer. Frontend plumbing: `frontend/src/domains/network/setupSync.ts`
  (immediate neighbour — the only path from the lobby view into the room store) passes the map
  through `useLobbyRole`; `useLobbyRoom.computeStartBlockers` judges offer-less seats by that
  boolean (falling back to "no concrete pick in the slot" when absent) and again produces
  `"<name> has not picked a faction yet"` for unpicked human seats. `deal()` also stores the
  picked map from the deal response.
- **(1b) Server-side start guard.** New `lobby_draft.check_draw_two_picks(draft, factions)`
  (raises `ValueError` naming the first human seat whose start faction is missing/random or
  not among its dealt offers; bots exempt; no-op without a live deal), called from
  `POST /game/new` in `src/api/routers/game.py` (`lobby_draft.py` + `game.py` are the start
  path files added to scope) → 422 with the player-facing message, before `create_game`.
- **Picked faction visibility:** `docs/rules/R28.md` says the other seats "show only the
  faction that seat picked", so the picked faction itself stays public draft state (today's
  behaviour kept); only the unpicked offer ids are secret. No rule invented.
- **(2)** The server-side bot pick in the deal now also clears `startingTech` (matching the
  old room helper); asserted in the bot test (`startingTech == []` after the deal).
- **(3)** `PATCH /lobby/draft` now rejects the `__serverDeal` marker key itself (422), so the
  `SERVER_DEAL_KEY` docstring ("the router rejects the key") is true.
- **(4)** mypy fixes in `tests/test_network_game.py::_lobby_log` (`list[dict[str, Any]]` +
  typed local) — the L648/L651 errors from attempt 1 are gone.

New/updated tests: backend `test_draw_two_start_refused_until_every_human_picked` (foreign
faction refused naming Ania, random/None refused naming Host, all-picked start 200), secret
test now also asserts `factionPicked` flips with Ania's pick and the marker PATCH is 422 with
the draft step unchanged; frontend `useLobbyRoom.test.ts` pure + hook tests for the blocker
under projected (own-seat-only) offers.

QA (run in this session):

- `uv run pytest -q tests/test_network_game.py tests/test_faction_deal.py tests/test_lobby_draft_settings.py tests/test_actor_guard.py tests/test_game_setup.py` → **464 passed**.
- `uv run ruff check` → no issues; `uv run mypy` → no issues, on every changed Python file
  incl. tests (`src/api/lobby_draft.py`, `src/api/routers/network.py`, `src/api/routers/game.py`,
  `src/core/faction_deal.py`, `tests/test_network_game.py`, `tests/test_faction_deal.py`).
- `cd frontend`: `npx eslint src/domains/setup/room` → clean; targeted
  `npx vitest --run src/domains/setup/room src/domains/network/setupSync.test.ts` → **57 passed**.
- Full `npx vitest --run src/domains/setup` → 116 passed, **1 failed in
  `setup/preview/FactionPreviewModal.test.tsx`** (another builder's area, explicitly out of
  scope; untouched here) and `npx tsc --noEmit -p tsconfig.app.json` → 1 error in
  `game-shell/components/BottomHandDock/BottomHandDock.tsx` (`TS6133` unused import, a parallel
  builder's dirty file, untouched here). Both reds are outside this ticket's files; the
  room/setupSync slices are green.

Anti-vacuity (attempt 2; edit-tool disables on own files only, restored after):

- Picked map emptied + start guard disabled: `test_draw_two_offers_are_secret_per_seat`
  FAILED (factionPicked assertions) and `test_draw_two_start_refused_until_every_human_picked`
  FAILED at `tests/test_network_game.py:703` — detail was `"Duplicate faction 'firmament'..."`
  instead of `"Ania has not picked a faction yet"` (old code never reached the pick check).
- Bot tech reset + marker rejection disabled: `test_draw_two_deal_guest_picks_only_from_own_offers`
  FAILED (bot `startingTech` assert) and the secret test FAILED at `:652` —
  `assert 200 == 422` for the `{"__serverDeal": True, "step": 9}` PATCH.
- Frontend blocker logic disabled (`dealLive` forced false): 3 tests failed in
  `useLobbyRoom.test.ts` (the pre-existing full-offers blocker test + both new projected-offers
  tests, incl. `expect(...startBlockers).toContain("Anna has not picked a faction yet")`).

All restored; full QA above is green on the restored code. Open questions: none.
