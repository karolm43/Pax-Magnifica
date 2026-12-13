---
id: T-0469
title: Lobby faction pool and "draw two, pick one" deal on the server
status: open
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
