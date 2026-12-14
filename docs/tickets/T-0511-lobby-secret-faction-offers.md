---
id: T-0511
title: Lobby draw-two offers are secret per seat; host cannot rewrite them; deal uses catalog names and fair weights
status: open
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
