---
id: T-0657
title: PAX The Prophet's Tears (Absol) - its passive never exhausts the relic and works while it is exhausted
status: done
owner: builder
scope: backend
created: 2026-12-16
---

## Goal

In a PAX game the holder of The Prophet's Tears may ignore 1 prerequisite or draw 1 action card EVERY time they
research a technology (or use a faction ability instead of researching), as the Absol card says. Using it does
not exhaust the relic, and the passive keeps working whatever the relic's exhausted state. The ACTION (research 2
technologies, then purge) is unchanged. Official games keep the official card ("you may exhaust this card ...").

## Context

- Card text (PAX, `assets/data/relics/absol.json`, `absol_prophetstears`): "When you would research a technology or
  use a faction ability instead of researching a technology, you may ignore 1 prerequisite or draw 1 action card.
  ACTION: Research 2 technologies, then purge this card. Faction abilities cannot prevent you from researching these
  technologies." - the first clause has no "exhaust this card": it is a passive.
- Rules: `docs/rules_tirules/R_exhausted.md:14`, `R_readied.md:21` ("Passive abilities on an exhausted card are still
  in effect while that card is exhausted"); `docs/rules_pax/C_relics.md:261-270` and
  `docs/rules_pax/SOURCE_absol_faq.md:238-242` call it "the passive"; `docs/rules/R59.md:47` (PAX re-registration,
  says nothing about exhausting); `docs/rules/R59.md:29` is the official card (exhausts - correct for official).
- Original intent: `docs/tickets/T-0120-pax-exploration-and-relics-a.md:33` ("free use").
- Bug (audit 2026-12-16): `src/core/hooks/relics_combat.py:239-242` (`POINT_TECHNOLOGY_IGNORE_PREREQUISITE` uses
  `_ready_ids("prophetstears")`), `:245-246` (`_pax_tears_ready` requires `relics.is_ready`), `:254-256`, `:268-270`
  and `:294-296` (draw and faction-replacement paths call `exhaust.exhaust_relic(..., "prophetstears")` and refuse
  when exhausted). The official handler `relics_combat.py:159-190` is correct and stays.
- Tests that encode the wrong behaviour: `tests/test_pax_relics_a.py:701-712`,
  `tests/test_pax_relic_immunity.py:1378-1412` (asserts `exhausted_relics == ["prophetstears"]`).
- Balance note (not a decision for this ticket): `docs/plans/pax-strength-scan.md:40` already rates this card "high"
  because the passive is not exhausted - that is the card as printed.
- Guards: `tests/test_ruling_coverage.py`, `tests/factions/test_flows_relics.py` (flow coverage), `tests/test_activity.py`.

## Steps

1. `src/core/hooks/relics_combat.py` - PAX Prophet's Tears: the prerequisite-ignore permit and the draw offer are
   active while the player holds the relic (no `is_ready` gate) and never call `exhaust_relic`; once per research
   (one research = one use: ignore 1 prerequisite OR draw 1 card); the faction-ability path (Nekro Propagation)
   likewise. Official branch untouched.
2. `tests/test_pax_relics_a.py`, `tests/test_pax_relic_immunity.py` - rewrite the two cases: using the passive leaves
   `exhausted_relics` unchanged; with the relic exhausted by another effect the passive still works; two researches
   in one round both get the bonus; official card still exhausts (existing official test green).
3. `docs/rules/R59.md:47` - add "the passive does not exhaust the relic and works while it is exhausted
   (R_exhausted)".

## Done when

- PAX: two technology researches in the same round each may ignore 1 prerequisite (or draw 1 card); the relic is
  never exhausted by it (test fails with step 1 reverted).
- Official: Prophet's Tears still exhausts (official tests green).
- Guards green.

## QA

```bash
uv run pytest -q tests/test_pax_relics_a.py tests/test_pax_relic_immunity.py tests/test_relics.py tests/factions/test_flows_relics.py tests/factions/test_nekro.py tests/test_activity.py tests/test_ruling_coverage.py
uv run ruff check src/core/hooks/relics_combat.py tests/test_pax_relics_a.py tests/test_pax_relic_immunity.py
uv run mypy src/core/hooks/relics_combat.py
```

## Out of scope

- The purge-gated relic clauses flagged as borderline in the audit (Maw of Worlds, The Syncretone, Metali Void
  Shielding) - "purge this card" abilities are active abilities; the readiness gate there stays.
- Card balance.

## Result

### Changed files

- `src/core/hooks/relics_combat.py` — PAX Prophet's Tears branch only:
  - `POINT_TECHNOLOGY_IGNORE_PREREQUISITE` now returns the relic while the player holds it (`_holds_ids`,
    no `is_ready` gate), so the passive works while the relic is exhausted.
  - draw and faction-ability-replaces-research offers check only ownership, draw without calling
    `exhaust_relic`, and note the ability use in the Activity feed.
  - the plan's `relic:prophetstears` skip still goes through `technology.apply_research`, which
    exhausts `plan.exhaust_relics`; private WHEN/AFTER hooks snapshot the relic's exhausted state
    (temporarily readying an exhausted card so the skip's exhaust is observable), restore the exact
    pre-research state and record whether the skip was used; when the skip was used the draw offer
    is withdrawn (one research = ignore 1 prerequisite OR draw 1 card). The replaced-research
    cleanup hook restores the snapshot after Nekro Propagation. Official branch untouched.
- `tests/test_pax_relics_a.py` — updated the passive/faction cases (no exhaust) and added tests:
  two researches in one round each ignore 1 prerequisite, two researches each draw 1 card, and the
  passive works while exhausted (skip and draw) without changing `exhausted_relics`.
- `tests/test_pax_relic_immunity.py` — `C_relics/the-prophet-s-tears/2` no longer expects exhaustion;
  also asserts the replaced-research draw works and leaves an exhausted relic exhausted.
- `docs/rules/R59.md` — line 47: passive never exhausts the relic and works while exhausted
  (`R_exhausted`), once per research.

### QA

- `uv run pytest -q tests/test_pax_relics_a.py tests/test_pax_relic_immunity.py tests/test_relics.py tests/factions/test_flows_relics.py tests/factions/test_nekro.py tests/test_activity.py tests/test_ruling_coverage.py` → **497 passed**
- `uv run ruff check src/core/hooks/relics_combat.py tests/test_pax_relics_a.py tests/test_pax_relic_immunity.py` → clean
- `uv run mypy src/core/hooks/relics_combat.py` → clean (also `tests/test_pax_relics_a.py tests/test_pax_relic_immunity.py` clean)
- Extra guard check: `uv run pytest -q tests/test_pax_literal_guard.py -k "occurrence or allowlist or gated or scan"` → 9 passed
- `uv run pytest -q tests/test_tickets.py` → passed (11 passed in that run with `test_pax_ruling_coverage.py`, where the PAX ruling coverage test failed with ~66 unclassified `docs/rules_pax` points from the parallel docs change; not in this ticket's QA and untouched).

### Anti-vacuity

Temporarily disabled the PAX production change in `relics_combat.py` (old `is_ready` gate in
`_pax_tears_ready`, early `return` in the WHEN/AFTER marker hooks, `exhaust_relic` back in the draw
handler), then ran:

- `test_prophets_tears_pax_passive_ignores_prerequisite_without_exhausting_twice` → failed at
  `tests/test_pax_relics_a.py:909: assert 'prophetstears' not in ['prophetstears']`
- `test_prophets_tears_pax_passive_draws_twice_without_exhausting` → failed at
  `tests/test_pax_relics_a.py:943: assert 'prophetstears' not in ['prophetstears']`
- `test_prophets_tears_pax_passive_works_while_exhausted` → failed at
  `tests/test_pax_relics_a.py:981: StopIteration` (no draw offer while exhausted)

Restored the change and reran the full QA list: 497 passed.

### Open questions / notes

- `technology.apply_research` exhausts `plan.exhaust_relics` for a relic skip; the PAX-only
  snapshot/restore hooks keep the fix inside `relics_combat.py` without touching `technology.py`.
  The private marker uses `effect_seq` transiently inside one `apply_research` call and is removed
  before any commit.
- `tests/test_pax_ruling_coverage.py` currently reports missing test citations for new
  `docs/rules_pax` points owned by the parallel scribe; not changed here.

### Attempt 2

Reviewer changes applied: never-exhaust plan fact instead of snapshot/restore.

#### Changed files

- `src/core/rules_hooks.py` — declared `POINT_TECHNOLOGY_IGNORE_PREREQUISITE_PASSIVE`
  (`technology.ignore_prerequisite_passive`): PERMIT hook consulted by `plan_research`; absent
  means the relic skip exhausts (official), PAX registers it for a passive skip.
- `src/core/technology.py` — `ResearchPlan.passive_relics` holds relic skips whose "ignore 1
  prerequisite" does not exhaust (hook-point exception, no `if relic == ...`); `apply_research`
  passes `passive_relics` in `research_ctx` and does not exhaust them; central exhaust loop
  carries the exception comment. `test_rulings_jolnar` positional `ResearchPlan(...)` unchanged
  because the field defaults to `()`.
- `src/core/hooks/relics_combat.py` — removed the WHEN/AFTER snapshot/restore markers and the
  replaced-research cleanup. PAX registers the passive-hook exception (held check, exhausted
  included), notes the ignore use in the Activity feed, and the draw offer condition excludes a
  research whose plan already used the passive skip (`ctx["passive_relics"]`, one research = one
  use). Renamed `_pax_tears_ready` → `_pax_tears_held`; draw/faction use the explicit held check.
- `tests/test_pax_relics_a.py` — assert `plan.passive_relics` / empty `plan.exhaust_relics`;
  existing skip/draw/exhausted tests unchanged otherwise.
- `tests/test_pax_relic_immunity.py` — Nekro test now runs the real path through
  `technology.research` / `apply_research` (Propagation replaces the research; offer raised by
  `FACTION_ABILITY_USED`), both ready and already exhausted.
- `tests/test_activity.py` — appended PAX Prophet's Tears passive assertion: the
  `ability_used` note "ignored 1 prerequisite" appears and there is no `relic`/`exhausted` fact.
- `tests/test_pax_literal_guard.py` — allowlist counts follow the rename (`_pax_tears_held`) and
  the removed handler literals (guard maintenance).
- `docs/rules/R59.md` — line 47 (already from attempt 1): passive never exhausts, works while
  exhausted, once per research.

#### QA

- `uv run pytest -q tests/test_pax_relics_a.py tests/test_pax_relic_immunity.py tests/test_relics.py tests/factions/test_flows_relics.py tests/factions/test_nekro.py tests/test_activity.py tests/test_ruling_coverage.py tests/test_technology.py` → **passed** (run together with the guard tests below: 540 passed)
- `uv run pytest -q tests/test_hook_coverage.py tests/test_pax_literal_guard.py` → passed
- `uv run ruff check src/core/rules_hooks.py src/core/technology.py src/core/hooks/relics_combat.py tests/test_pax_relics_a.py tests/test_pax_relic_immunity.py tests/test_activity.py tests/test_pax_literal_guard.py` → clean
- `uv run mypy src/core/rules_hooks.py src/core/technology.py src/core/hooks/relics_combat.py tests/test_pax_relics_a.py tests/test_pax_relic_immunity.py tests/test_activity.py` → clean
- `uv run python -m src.audit.hook_coverage --write` not needed: `test_hook_coverage.py` is green (no golden doc check).
- `tests/test_pax_ruling_coverage.py` still fails on ~66 new `docs/rules_pax` points from the
  parallel scribe (not in ticket QA, untouched); `tests/test_ruling_coverage.py` is green.

#### Anti-vacuity

Temporarily reverted the attempt-2 production change in `relics_combat.py` (old readiness gate
in `_pax_tears_held`, passive hook returning `False`, draw condition without the
`passive_relics` check), then ran:

- `test_prophets_tears_pax_passive_ignores_prerequisite_without_exhausting_twice` → failed at
  `tests/test_pax_relics_a.py:907: assert () == ('prophetstears',)` (`plan.passive_relics` empty)
- `test_prophets_tears_pax_passive_works_while_exhausted` → failed at
  `tests/test_pax_relics_a.py:964: assert () == ('prophetstears',)`
- `test_prophets_tears_draws_when_a_faction_ability_replaces_research` → failed at
  `tests/test_pax_relic_immunity.py:1422: StopIteration` (no offer while exhausted)
- `test_pax_prophets_tears_passive_use_is_noted_without_exhaust_fact` → failed at
  `tests/test_activity.py:2174` (ability_used note absent)

Restored and reran the full QA set: 540 passed.

#### Open questions

- None. The private snapshot/restore machinery from attempt 1 is deleted; exhausted-by-another-
  effect state is never touched by the passive.
