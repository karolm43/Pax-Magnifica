---
id: T-0120
title: Code PAX exploration cards and 8 PAX relics with small deltas
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the Black Spectrum exploration cards and these PAX relics resolve by their PAX text, while an
official game is unchanged: Abandoned Warehouses (4 copies), Demilitarized Zone, Freelancers (3 copies); relics
The Obsidian, Dynamis Core, Dominus Orb, The Codex, The Crown of Emphidia, JR-XS455-0, Heart of Ixth, The Prophet's
Tears.

## Context

- Cards: bsp_abandoned_warehouses1-4, bsp_demilitarized_zone, bsp_freelancers1-3 (`assets/data/explores/black_spectrum.json`
  vs `explores.json`); absol_obsidian, absol_dynamiscore, absol_dominusorb, absol_codex, absol_emphidia, absol_jr
  (`assets/data/relics/absol.json`), bsp_heartofixth (`relics/black_spectrum.json`), absol_prophetstears.
- Gate: every official relic/explore effect is off in PAX (`rules_hooks.py:883-901,1061-1081`,
  `exploration.py:670-699`); register with `register_effect("relics:<id>", variant=…)` (`rules_hooks.py:764-783`) or
  `register_instant(…, variant=…)` (`exploration.py:626`). This ticket proves the `variant=` path for relics and
  explores.
- Rulings report (2026-12-05), reuse: obsidian = identical reprint, register only (`relics_passive.py:124,151`);
  dynamiscore `relics_actions.py:157` (TG = 2× printed commodity, max 10 — amount read from the card text,
  `docs/PAX_COVERAGE.md:21-23`); dominusorb `relics_events.py:39,141`, `POINT_MOVEMENT_MOVE_VALUE` (+1 move, window
  "after you activate"); codex `relics_actions.py:103,130` + TURN/END exhaust (discard ≤3 action cards, draw as
  many); emphidia `relics_events.py:88,121` (explore 1 controlled planet of the active system, no exhaust; purge at
  START of status phase); jr `relics_actions.py:457,533`, `declare_agent_relic` (`relic_actions.py:99`) — ACTION
  rewritten; heartofixth `relics_combat.py:138` + "end of your turn, ready" (`GameEvent.TURN`, `Moment.END`);
  prophetstears `relics_combat.py:160-182`, `technology.py:461` (free use + faction-ability path; ACTION research 2,
  purge); abandoned warehouses `exploration.py:472-506` (variant handler, no inherit); DMZ attach is data-driven,
  official cleanup already suppressed (`exploration.py:726-737`) — add the "remove units → another planet / ground
  forces to space" clause; freelancers `exploration.py:326-338`, cost −1 (`ProductionGrant` has no cost field — add
  one, ride the same production form).
- Stale R text to fix: `R59.md:7` (relic without code is inert in PAX, no manual fallback — `R67.md:197-204`).
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`: Heart of Ixth "any die" — follow `C_relics.md:47` and the current engine scope, record the gap if only
  combat dice are covered; Abandoned Warehouses commodity cap (`C_exploration_cards.md:8`); DMZ removal before the
  attach (record — no ruling); Freelancers `C_exploration_cards.md:44-45`; Prophet's Tears "instead of a faction
  ability" — record the reading. A card with no reasonable analogue stays `text-only`.
- Kit `tests/pax_kit.py`; Activity; every relic ACTION pops up for the player and the bot.

- Also here (orchestrator decision 2026-12-06): teach exploration a multi-position queue (several planets in
  different systems explored one after another) so Absol Swords to Plowshares (T-0122, declared `partial`) can be
  completed; drop its `partial` and add its outcome test.

## Steps

1. `src/core/hooks/relics_*.py`, `exploration.py`, `game_state.py` (ProductionGrant cost) — PAX registrations.
2. `tests/test_pax_relics_a.py` (new) — one `PaxCardCase` per card.
3. `docs/rules/R59.md` fix + PAX entries.

## Done when

- The coded cards show `coded`; official relic and exploration tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_relics_a.py tests/test_relics.py tests/test_exploration.py tests/test_pax_literal_guard.py
```

(Skip a file that does not exist; name the replacement in `## Result`.)

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117. Never push.

## Out of scope

- Relics B (T-0121), Shard of the Throne, agendas, frontend.

## Decisions for review
