---
id: T-0124
title: Code the 8 Absol ministers, Galactic Crisis Pact, Imperial Arbiter and Absol's Political Secret
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the Absol ministers let their holder follow their strategy card's secondary without a command token
plus their extra effect, Galactic Crisis Pact and Imperial Arbiter work by their Absol text, and Absol's Political
Secret lets its holder vote with up to 3 of the giver's planets, while an official game is unchanged.

## Context

- Depends on T-0122. Read its `## Context` (deck, gate, `variant=` under the official id, gap policy) and `## Result`.
- M4 secondary without a command token exists: `strategic_action.secondary_without_token` (`strategic_action.py:85`),
  `POINT_STRATEGY_SECONDARY_FREE` (`rules_hooks.py:159`), `command_tokens.register_secondary_alternative` (~401);
  used by the official `_crisis` (`hooks/agendas_directives.py:441-458`).
- M7 new: vote with another player's planets — `voting_planets` is per player (`agenda_phase.py:448`).
- Cards (official id → Absol core): minister_antiquities (follow Imperial free; a relic instead of scoring);
  minister_commerce (follow Trade free; +1 TG per neighbour when replenishing — `C_agendas.md:180-182` kept);
  minister_exploration (Leadership secondary +1 token; explore after a tactical action); minister_industry (follow
  Construction free, no token, no placement; space dock PRODUCTION +4 — combo with PAX space docks T-0113);
  minister_peace (follow Diplomacy free; strategy token + a note to end a turn — `C_agendas.md:200-203` kept);
  minister_policy (follow Politics free; controls the status-phase action-card deal); minister_sciences (follow
  Technology free; no resources); minister_war (follow Warfare free; ACTION exhaust + strategy token to lift a board
  token); crisis (all follow the elected secondary free; top voter may pay a strategy token for the primary);
  arbiter (elected gains the card + notes in vote order; end of strategy phase: token + ≤8 influence to swap);
  `absol_<color>_ps` (exhaust ≤3 of the giver's planets to vote as if yours; the official ps stays inert).
- Rules `docs/rules/R67.md` §67.8, `R51.md`; rulings `C_agendas.md`, `C_promissory_notes.md`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review` (M7: the holder picks the planets, they are exhausted as the giver's; votes count as the holder's).
  A card with no reasonable analogue stays `text-only`.
- Political Secret pops up automatically in the vote window; ministers' free secondary appears in the existing
  secondary offer. Kit `tests/pax_kit.py`; Activity; flows in `tests/factions/` only if a faction is involved.

## Steps

1. M7 in `agenda_phase.py` with tests.
2. `src/core/hooks/agendas_*.py`, promissory registration for the PS — `variant=` registrations.
3. `tests/test_pax_agendas_2.py` (new) — one `PaxCardCase` per card.

## Done when

- The 11 cards `coded`; official agenda / strategy tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_agendas_2.py tests/test_pax_agendas_0.py tests/test_agenda_phase.py tests/test_strategic_action.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117. Never push.

## Out of scope

- Other Absol batches, frontend.

## Decisions for review
