---
id: T-0469
title: Lobby faction pool and "draw two, pick one" deal on the server
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

The host can limit which factions a Random pick may land on (the random pool), and can turn on
"draw two, pick one": the server deals each seat 2 different factions from the pool, and each player picks
one of their two. The deal is fair. It comes from the server's seeded RNG, a guest cannot reroll it, and it
never breaks the one-Keleres-family and Keleres-mentor constraints.

## Context

- Rules: `docs/rules/R28.md:32-36,43-45` (one per family; random picks), `docs/rules/R62.md:386`
  (Keleres needs an unused mentor: Argent / Mentak / Xxcha). T-0466 records the pool and the deal as house
  options.
- Lobby draft today: `src/api/lobby_draft.py` (duplicate check at `:177`). `PUT/PATCH /lobby/draft` lives
  in `src/api/routers/network.py:145-174`. Draft shape (frontend mirror):
  `frontend/src/domains/network/setupSync.ts:24-35`. Guest-editable fields: `setupSync.ts:38`.
- Playable factions: `GET /factions` (`src/api/routers/game.py:240-263`, `FactionInfo` in
  `src/api/schemas/setup.py:67-107`). Family grouping for Keleres variants:
  `frontend/src/domains/setup/factionVariants.ts:197-219`. The backend equivalent is in `src/core/setup_service.py`
  (find the family helper used by the 422 at R62:386).
- RNG: no `random` module in `core/`. Take a seedable RNG, as `src/core/new_game.py` does.
- Guard `tests/test_actor_guard.py`: the new mutating route takes `dependencies=[HostOnly]`.
- No dependency on T-0467/T-0468 (disjoint files). T-0470 and T-0471 also edit `src/api/routers/network.py`
  and `src/api/lobby_draft.py`, so they run after this ticket.

## Steps

1. `+src/core/faction_deal.py` — pure functions:
   - `validate_pool(pool, catalog, seats, per_seat) -> None`: `ValueError` when the pool is smaller than
     `seats * per_seat` distinct families, or when it contains a Keleres variant while every mentor family is
     also in the pool and could all be dealt.
   - `deal_offers(pool, seat_count, per_seat, rng) -> list[list[str]]`: distinct families across all
     offers; a Keleres variant is offered only with its mentor not offered to anyone.
2. `src/api/lobby_draft.py` — host-only draft fields `factionPool: list[str] | null` (null = all playable) and
   `drawTwo: bool`, plus `factionOffers: dict[seat, list[str]]` written only by the server. A guest PATCH that
   sets `factionId` outside its seat's offer → 422.
3. `src/api/routers/network.py` — `POST /lobby/deal-factions` (HostOnly): validates the pool, deals with the
   server RNG, stores the offers in the draft, bumps `version`, and clears any `factionId` that is no longer
   offered. Changing the pool or toggling `drawTwo` off clears the offers.
4. `+tests/test_faction_deal.py` — pool too small → error; 6 seats × 2 offers are all distinct families;
   Keleres never dealt together with its mentor; same seed gives the same deal.
5. `tests/test_network_game.py` — API: host deals; a guest picks one of the two (200) or a third faction
   (422); a guest calling deal → 403.

## Done when

- With `drawTwo` on, each seat holds exactly 2 offered factions after the deal, and no family repeats.
- A guest can only pick from their own two. The host can redeal.
- Random-pool limits are stored in the draft for the frontend resolver (T-0473).

## QA

```bash
uv run pytest -q tests/test_faction_deal.py tests/test_network_game.py tests/test_actor_guard.py tests/test_setup_factions.py
uv run ruff check src/core/faction_deal.py src/api/lobby_draft.py src/api/routers/network.py tests/test_faction_deal.py
uv run mypy src/core/faction_deal.py src/api/lobby_draft.py src/api/routers/network.py tests/test_faction_deal.py
```

## Out of scope

- Milty draft, slices, position drafting (not ordered).
- Frontend (T-0473 / T-0474).
- `src/engine/` (bots get their seat's first offer through the lobby UI in T-0473).

## Result

Changed files (in scope only):

- `src/core/faction_deal.py` (new): pure `validate_pool` / `deal_offers` over the
  registry catalog. Unknown or unplayable ids and pools with fewer distinct
  families than `seats * per_seat` raise `ValueError`; a tight pool (exactly as
  many families as offers) that contains a variant together with its mentor
  (the Keleres + Argent/Mentak/Xxcha case) is rejected. The deal is distinct by
  family, never deals a variant with its mentor, and draws only from the
  injected seeded RNG.
- `src/api/lobby_draft.py`: host-only draft fields `factionPool`
  (`list[str] | null`, null = all playable) and `drawTwo`, plus server-written
  `factionOffers` keyed by seat index. Changing the pool or toggling `drawTwo`
  off clears the offers; offers follow their slot on a player swap; with offers
  live, setting a seat's `factionId` outside its own offers is a `ValueError`
  (422) — clearing/`__random__` still allowed.
- `src/api/routers/network.py`: `POST /lobby/deal-factions` (`HostOnly`, hence
  guest → 403): validates the pool (422), deals with the server RNG (optional
  `seed` body for tests), stores the offers via the host draft patch (version
  bumped, persisted by `SeatRegistry`), and clears any picked `factionId` no
  longer offered. Dealing while `drawTwo` is off → 422.
- `tests/test_faction_deal.py` (new) and an API scenario in
  `tests/test_network_game.py` (host deals; guest picks one of their two → 200,
  a third faction → 422; guest deal → 403; redeal, pool-change and toggle-off
  clearing).

QA (run in this session):

- `uv run pytest -q tests/test_faction_deal.py tests/test_network_game.py tests/test_actor_guard.py tests/test_setup_factions.py` → **407 passed**.
- `uv run ruff check src/core/faction_deal.py src/api/lobby_draft.py src/api/routers/network.py tests/test_faction_deal.py tests/test_network_game.py` → no issues.
- `uv run mypy src/core/faction_deal.py src/api/lobby_draft.py src/api/routers/network.py tests/test_faction_deal.py` → success, no issues.
- Skipped: full suite (per instructions; other builders' in-flight edits to
  `setup.py`/`new_game.py`/`game.py` were not touched).

### Anti-vacuity

Temporarily disabled the mentor constraint in `deal_offers` and the
offer check in `apply_patch` (edit-tool on own files only), ran the new tests:

- `test_keleres_is_never_dealt_together_with_its_mentor` FAILED —
  `tests/test_faction_deal.py:71: AssertionError: (1, ['sol', 'mentak', 'keleresa', ...])`;
  `assert 'argent' not in ['sol', 'mentak', 'keleresa', ...]`.
- `test_draw_two_deal_guest_picks_only_from_own_offers` FAILED —
  `tests/test_network_game.py:557: AssertionError` with `assert 200 == 422`
  (a foreign dealt faction was accepted).

Both edits restored; the same tests then pass (407 passed above).

Open questions: none. Note `seats.py` needed no change — the deal endpoint
writes the offers through the existing host `patch_draft` path.
