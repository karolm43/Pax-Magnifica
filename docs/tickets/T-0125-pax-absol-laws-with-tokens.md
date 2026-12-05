---
id: T-0125
title: Absol law control tokens plus 12 Absol laws and voting changes
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game Absol laws can carry players' control tokens that are spent or read as the law says, and these 12
Absol laws work by their Absol text, while an official game is unchanged: Articles of War, Checks and Balances,
Committee Formation, Enforced Travel Ban, Executive Sanctions, Fleet Regulations, Nexus Sovereignty, Political
Censure, Representative Government, Search Warrant, Shared Research, Term Limits.

## Context

- Depends on T-0122. Read its `## Context` and `## Result`.
- **M3 law control tokens (new):** `decks.agenda_laws` stores only the outcome (`game_state.py:401-414`). Add state
  for control tokens on a law (owner + count), a spend action (offer for the player and the bot, `actor:` on the
  route, Activity) and the return rules. Gap reading: tokens come from the player's reinforcements and go back to
  them when spent or when the law leaves play.
- Cards (official id → Absol core): articles_war (3 tokens; mechs lose abilities; discard a token to ignore it for
  one tactical action — combo with PAX mechs T-0116); checks (token; the chosen card passes to a player lacking one;
  Against wipes objective tokens and shuffles scored secrets — official `agendas_laws.py:187,203` / `C_agendas.md:35`
  not inherited, but "every player" principle kept); committee (card + notes in vote order; may be discarded to
  choose the elected player); travel_ban (3 tokens; wormholes off; discard a token to ignore for a turn); sanctions
  (token; hand limit 5 for token holders vs 3 — official `agendas_laws.py:103` not inherited); regulations (token;
  fleet pool 5 vs 4); nexus (Mallice owner pays 1 influence so the active player ignores the law); censure (+1 VP,
  speaker goes to the top voter; no action cards, no speaker); rep_govt (planets vote 1 each, Mecatol 2, no extra
  votes); warrant (non-elected top voter puts a token; the owner's secrets are face up; token holder takes
  discards); shared_research (frontier / anomaly movement; Against tokens into anomaly systems); limits (control
  tokens track who may not be speaker).
- Combo (plan ch. 11): Dictate Policy (PAX secret, T-0109) with Absol laws — add the test here.
- Rules `docs/rules/R67.md` §67.8, `R51.md` (`:62`, `:69` need PAX notes); rulings `C_agendas.md`,
  `R_agenda_card.md`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. A card with no reasonable analogue stays `text-only`.
- Kit `tests/pax_kit.py`; Activity; guard `tests/test_actor_guard.py` for any new route.

## Steps

1. M3 state + spend action + tests (`src/core/agenda_phase.py` / laws module, `src/api` thin route if needed).
2. `src/core/hooks/agendas_laws.py` (+ others) — `variant=` registrations.
3. `tests/test_pax_agendas_3.py` (new) — one `PaxCardCase` per card + the Dictate Policy combo.

## Done when

- The 12 cards `coded`; M3 has its own tests; official law tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_agendas_3.py tests/test_pax_agendas_0.py tests/test_agenda_phase.py tests/test_actor_guard.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117. Never push. A new route needs a server restart — note it in `## Result`.

## Out of scope

- Other Absol batches, frontend (a plain token display is a later UI ticket).

## Decisions for review
