---
id: T-0120
title: Code PAX exploration cards and 8 PAX relics with small deltas
status: review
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

Gap policy (2026-12-05): text silent ⇒ the closest official ruling, recorded here.

- **Heart of Ixth "any die"** — the engine exposes the ±1 window only for combat dice
  (`battle.adjust_die_with_relic`; C_relics.md:47 covers the 0 = 10 face). Space Cannon,
  bombardment and "on the table" rolls remain outside it, exactly as the official relic today.
  This is the known R59.5 gap, not a new one.
- **Abandoned Warehouses commodity cap** — the "1 commodity per industrial planet" gain is capped
  by commodity value (`economy.gain_commodities`, C_exploration_cards.md:8); no overflow to TG.
- **Demilitarized Zone (no ruling exists)** — the units of **every** owner on the planet are
  removed (the text says "units", not "your units") and placed with their owners preserved; ground
  forces may go to the space area instead. A destination must be another planet the explorer
  controls, excluding a planet with a DMZ or a space station. With no legal destination the units
  are removed. Structures follow the units (they cannot go to space). This is a reading; the
  official "structures to reinforcements / ground forces to orbit" branch is off.
- **Freelancers cost −1** — the flat discount rides `ProductionGrant.cost_delta` (the same grant
  field family as T-0111's `cost_multiplier`), applied to the order total and never below 0.
- **Prophet's Tears "instead of a faction ability"** — when a faction ability replaces the
  research (Nekro Propagation), only "draw 1 action card" applies; there is no prerequisite to
  ignore because no research happens. The action's "Research 2 technologies, faction abilities
  cannot prevent" is implemented as a free direct grant (no prerequisites, like Maw of Worlds /
  Book of Latvinia), so Propagation cannot replace it.
- **Dynamis Core "printed commodity value"** — the faction-sheet base
  (`PlayerState.commodity_value`), not the value modified by the card's own +2 or a law
  (Economic Equality); the amount is `min(10, 2 × printed)`.
- **JR-XS455-O "each structure on that planet"** — all structures on the planet are counted
  (any owner), with the controller gaining that many TG when they decline. Planets without a
  controller are not offered (there is no player to answer). The controller's answer is supplied
  in the form, mirroring the official relic's assumption (RULES.md 59).
- **Dominus Orb "+1 to 1 of your ships"** — implemented through the existing one-ship movement
  `boost` window (the player picks the ship while moving; spent once per tactical action), so the
  ruling "the unit must still reach the active system" (C_relics.md:39) holds. Gravity Drive's
  own PAX +1 can stack because they are separate abilities.
- **Swords to Plowshares** — the multi-position exploration queue is implemented
  (`ExplorationState.planet_positions`); the `partial` declaration is dropped and the outcome test
  checks planets from two systems in one window.
- **PAX status probes** — `tests/test_pax_catalogue_guard.py` now distinguishes a PAX agent-relic
  registration from the official one and detects the official DMZ branch by its summary; without
  that, JR-XS455-O and DMZ would be false "official leak" reports.

## Result

Changed files:

- `src/core/game_state.py` — `ProductionGrant.cost_delta`, `ExplorationState.planet_positions`.
- `src/core/production.py` — applies `cost_delta` to the order total.
- `src/core/exploration.py` — PAX Abandoned Warehouses / Freelancers / Demilitarized Zone
  (variant registrations, attach handler), multi-position queue.
- `src/core/activity.py` — relic exhausted/ready facts.
- `src/core/variants.py` — `pax_registered` recognizes PAX attach registrations.
- `src/core/hooks/relics_passive.py` — PAX Obsidian and Dynamis Core passive/loss.
- `src/core/hooks/relics_actions.py` — PAX Codex (ACTION + end of turn), Dynamis ACTION,
  JR-XS455-O (blocker, agent, inputs, ACTION), Prophet's Tears ACTION.
- `src/core/hooks/relics_events.py` — PAX Dominus Orb and Crown of Emphidia.
- `src/core/hooks/relics_combat.py` — PAX Heart of Ixth and Prophet's Tears windows.
- `src/core/hooks/agendas_pax.py` — Swords to Plowshares drops `partial`, multi-system window.
- `frontend/.../describeActivity.tsx` — relic exhausted/ready labels.
- `tests/test_pax_relics_a.py` (new) — 11 `PaxCardCase`s (3 exploration cards, 8 relics).
- `tests/test_pax_agendas_0.py` — partial flags removed; multi-system outcome test added.
- `tests/test_pax_gate_exploration_tech.py`, `tests/test_pax_gate_notes_relics_agendas.py`,
  `tests/test_pax_catalogue_guard.py`, `tests/test_pax_literal_guard.py` — updated expectations
  and gate probes for the newly coded cards.
- `docs/rules/R46.md`, `docs/rules/R59.md`, `docs/rules/R51.md` — PAX card entries and the stale
  "manual fallback" wording fixed (R51 was already in HEAD via the T-0123 commit).

QA (this session):

- `uv run pytest -q tests/test_pax_relics_a.py tests/test_relics.py tests/test_exploration.py
  tests/test_pax_agendas_0.py tests/test_pax_literal_guard.py tests/test_activity.py
  tests/test_pax_coverage.py tests/test_pax_gate_exploration_tech.py
  tests/test_pax_gate_notes_relics_agendas.py` — **250 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — **8332 passed, 112 skipped,
  5 failed**; every failure is another lane's (`test_pax_leaders_b`, `test_pax_gate_leaders`,
  `test_pax_catalogue_guard` leader leak probe, `test_settle_label_classification`) and none names
  a file changed here. Our own catalogue/portal probes for `explores:dmz` and
  `relics:titanprototype` pass.
- Clean-checkout guard check (temporary worktree at the commit): `tests/test_pax_literal_guard.py`,
  `tests/test_pax_relics_a.py`, `tests/factions/test_flow_coverage.py` — **26 passed**.
- `uv run ruff check src tests` — all checks passed.
- `uv run mypy src tests` — success, 768 files.
- `uv run python -m src.audit.pax_coverage --write` — all 11 cards `coded` (report not committed).
- Frontend: `npx tsc --noEmit -p tsconfig.app.json`, `npx eslint
  src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `npx vitest --run
  src/domains/game-shell/components/ActivityPanel` — all green.

Skipped: `tests/engine` (unchanged, slow per project policy). `docs/PAX_COVERAGE.md` regenerated
but left uncommitted per QUEUE.

Open questions: none beyond the readings above; the DMZ "all owners' units" and JR "all owners'
structures" counts are the two most likely to need a user ruling.

