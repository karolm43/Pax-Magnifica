---
id: T-0657
title: PAX The Prophet's Tears (Absol) - its passive never exhausts the relic and works while it is exhausted
status: open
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
