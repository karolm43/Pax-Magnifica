---
id: T-0201
title: Assail flagship copy and Enervate for every puppeted player
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Assail's third clause works: at the start of their turn the Obsidian may treat their flagship as having the text
ability of one puppeted player's flagship until the end of that turn. Enervate's reveal resolves one borrowed
strategic action per puppeted player.

## Context

- Rulings: `docs/rules_pax/F_firmament.md` `## Assail` ([C] "you" = the Obsidian, until the end of that turn; a
  flagship without an ability gives nothing), `## Enervate`, `## Plot cards (general)` ([C] reveal resolves once per
  puppeted player, Marionettes).
- Gaps: `src/core/hooks/firmament_pax.py:354-359` (Assail partial), `:425-441` (Enervate returns after the first
  puppet).
- Copying another faction's flagship ability: find the existing pattern for borrowed abilities (e.g. Yssaril agent
  copies, Mahact commander/edicts) and reuse it - abilities are hooks, never `if faction ==`.
- Lane B, after T-0200 (same file).

## Steps

1. Assail: start-of-turn offer listing the puppeted players' flagships with a text ability; the chosen flagship's
   hooks act for the Obsidian's flagship until end of turn (variant-aware, central hook registry).
2. Enervate: the reveal loops over every puppeted player of that plot.
3. Remove both `declare_partial`; regenerate `docs/PAX_COVERAGE.md`.
4. Tests in `tests/test_pax_gate_plots.py`; API flows in `tests/factions/test_flows_firmament.py`; Activity lines.

## Done when

- Assail and Enervate `coded`; flows green.

## QA

```bash
uv run pytest -q tests/test_pax_gate_plots.py tests/factions/test_flows_firmament.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/hooks/firmament_pax.py
uv run mypy src/core/hooks/firmament_pax.py
```

## Out of scope

- `frontend/**`; other plots.

## Result

Both clauses are coded; neither `declare_partial` is left and `docs/PAX_COVERAGE.md` regenerated
(`bsp_assail`, `bsp_enervate` → `coded`).

### What changed

- `src/core/hooks/firmament_pax.py`
  - Assail, third clause: `TURN`/`START` optional hook `assail_copy` (one choice of the puppeted
    players' flagships that print a text ability; the puppet's flagship variant is resolved with
    its technologies and flipped breakthrough). The condition uses `oi.has_legal_answer` on the
    form, so the offer never appears with an empty option list, and `assail_copy` rejects a
    flagship without an ability. The choice creates the `genericcards:assail:flagship` effect
    (`Duration.TURN`, `silent` bookkeeping so the feed shows only the note), and
    `assail_copied_flagship` registers a
    `rules_hooks.register_unit_source_provider` returning that unit id — the same central
    borrowed-ability registry as Valefar Assimilator Z, so the copied flagship's `SOURCE_UNIT`
    hooks run for the Obsidian ("you" = the Obsidian). A flagship without text ability gives
    nothing: it is never an option (F_firmament Assail 3). A note on `abilities:marionettes`
    names the copy.
  - Enervate: `enervate_reveal_trigger` queues every puppeted player with a READY card in
    `genericcards:enervate:queue` (`Duration.TURN`, silent) and starts the first one;
    `enervate_next` (a `FACTION_ABILITY_USED` hook on `strategic_action.SECONDARY_CLOSED`, matched
    by the borrowed card's initiative) starts the next puppeted player's action when the previous
    secondary window closes, so two primaries are never open at once. The queue drops the effect
    when no puppet is left. `_enervate_queue` reads the effect through
    `active_effects.effects_for`; the no-window branch in `enervate_reveal` carries a comment
    explaining it needs an empty response queue (a table with no other player), so it cannot run
    in a real Enervate reveal. `enervate_reveal` now notes "performs <player>'s <card>".
- `tests/test_pax_gate_plots.py`: Assail copy + eventual expiry + a flagship without a text
  ability (no offer at all; never among the options); Enervate loop over two puppets (through
  real primary steps and secondary responses) and the skip of a puppet without a ready card.
- `tests/factions/test_flows_firmament.py`: API flows — the turn-start Assail copy offer/accept
  (effect data incl. `silent` + Activity fact) and Enervate performing one borrowed strategic
  action per puppet through `/strategy/primary-step` and `/strategy/secondary`.
- `tests/test_activity.py` (appended): the Assail copy note reaches the feed and the silent effect
  adds no second `effect` fact; the Enervate note reaches the feed.
- `docs/rules_pax/F_firmament.md`: the two fixed `## Implementation gaps` bullets removed; the
  Enervate order is recorded as `[C?] ⚠️ ASSUMPTION` and the gaps section points at it instead of
  saying `None.`
- `docs/rules/R62.md` §62.30: the PAX Assail and Enervate bullets describe the implemented
  behaviour instead of `Partial`, with the Enervate order marked as the assumption.
- `docs/PAX_COVERAGE.md`: regenerated with `uv run python -m src.audit.pax_coverage --write`, then
  reduced to this ticket's rows (assail/enervate → `coded`) and the summary counts
  (partial 13 → 11, coded 218 → 220); every other row is exactly HEAD's.

### QA

```bash
uv run pytest -q tests/test_pax_gate_plots.py tests/factions/test_flows_firmament.py tests/test_activity.py tests/test_tickets.py
# 151 passed in 15.67s
uv run ruff check src/core/hooks/firmament_pax.py
# No issues found
uv run mypy src/core/hooks/firmament_pax.py
# No issues found
```

Extra (not in the ticket's list, run because the module is a hook source): `tests/test_pax_coverage.py`,
`tests/test_hook_coverage.py`, `tests/test_ruling_coverage.py`, `tests/test_pax_windows_guard.py`,
`tests/test_no_hardcoded_data_guard.py`, `tests/test_pax_catalogue_guard.py`,
`tests/test_locality_guard.py`, `tests/factions/test_firmament.py` — all green when run (1666
passed); a parallel lane changed `technologies_pax.py` afterwards (see below).
`uv run ruff check` on the three test files is green.

### Anti-vacuity

- Assail: with `assail_copied_flagship` temporarily returning `[]` (production change disabled),
  `tests/test_pax_gate_plots.py::test_assail_turn_start_copies_the_chosen_puppet_flagship` failed at
  `assert rules_hooks.HookSource(rules_hooks.SOURCE_UNIT, "mentak_flagship") in
  rules_hooks.owned_sources(state, "p1")` (line 501). Restored → green (151 passed).
- Enervate: with `enervate_reveal_trigger` temporarily reverted to the old one-puppet `return`, both
  `tests/test_pax_gate_plots.py::test_enervate_resolves_one_borrowed_action_per_puppeted_player`
  (`StopIteration` in `_accept_enervate`, no second offer) and
  `tests/factions/test_flows_firmament.py::test_pax_enervate_performs_one_borrowed_strategic_action_per_puppet`
  (`No offer 'Enervate' for p1`) failed. Restored → both green.
- Review round, Assail gate: with `_assail_copy_ready` temporarily restored to "any puppet exists"
  (ignoring the flagship's ability), `tests/test_pax_gate_plots.py::test_assail_never_offers_a_puppet_flagship_without_a_text_ability`
  failed at `assert _offers(state, "p1", "Assail: copy") == []` (the offer had a zero-value option
  for the Saar flagship). Restored → green.
- Review round, silent effect: with `"silent": True` removed from the `ASSAIL_COPY` effect data,
  `tests/test_activity.py::test_pax_assail_flagship_copy_reaches_the_feed` failed at
  `assert not any(f.type == "effect" for f in entry.facts)` (a raw `Assail:flagship` effect fact
  appeared next to the note). Restored → green.

### Skipped / not run

- Full suite and `tests/engine/` (slow simulation) — not touched.
- `uv run mypy tests/test_activity.py` reports one pre-existing error at
  `tests/test_activity.py:1482` (`content_set = variants.PAX`, Literal assignment) — present on
  `HEAD`, not introduced here; the ticket only asks mypy on `firmament_pax.py`.
- `tests/test_pax_coverage.py` and `tests/test_pax_literal_guard.py` failed mid-block on a
  parallel lane's `technologies_pax.py` (GLS partial removed before its tests were updated); that
  lane has since updated them, and both files pass now (17 + 12).

### Open questions

For the user (not a reviewed ruling): with several puppeted players on Enervate, the reveal plays
their strategic actions one at a time in control-token order, each next one when the previous
card's secondary window has closed (two primaries cannot be open at once). Confirm or correct;
recorded as `[C?] ⚠️ ASSUMPTION` in `docs/rules_pax/F_firmament.md` `## Enervate` and in
`docs/rules/R62.md` §62.30.

`docs/PAX_COVERAGE.md` was regenerated from the whole working tree and then reduced to this
ticket's rows + counts; every other row is HEAD's, so the other lanes' in-flight cards are not
carried by this diff (their own regeneration will add them).
