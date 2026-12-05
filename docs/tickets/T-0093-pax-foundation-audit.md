---
id: T-0093
title: Audit how card behaviour is attached and whether the PAX gate covers it
status: done
owner: builder
scope: docs
created: 2026-12-05
---

## Goal

Before PAX stages P2-P7, we know for every card category where the official behaviour lives and whether a PAX game
can silently run official logic under PAX text. Output: one matrix the next session turns into a single
foundation-fix ticket. No code changes.

## Context

- 2026-12-05 incidents, all the same failure mode ("PAX text, official logic underneath"):
  - objectives: evaluators and amounts in tables (`src/core/objective_progress.py:43-62,762`,
    `objective_payment.py:38`); objectives have no variant category (`rules_hooks._SOURCE_CATEGORY`,
    `rules_hooks.py:910-920`), so no gate at all (T-0092 fixes the 11 numbers-only ones);
  - hardcoded numbers (`src/core/hooks/factions/jolnar.py:73` E-Res Siphons);
  - BSP commanders: merged into the official id, official hooks and unlock conditions still run
    (`letnev.py:455,479`, `l1z1x.py:85,454-465`, `ghost.py:657-664`, `muaat.py:501-520`; R67 §67.6);
  - Alliance taken as a separate card (T-0076 → T-0091).
- Gate today: `rules_hooks.variant_active` vs `registry.variant_replaced`, `effect_for` / `inputs_for` /
  `ability_for`, `inherit_official` (T-0077), `variant_delta_registered`, `variants.pax_component_status` (T-0078).
  Overlay: `src/core/variants.py` (`overlay`, `merge`, `target`). Docs: `docs/WARIANTY.md`, `docs/rules/R67.md`
  §67.8 (point 7: every app mechanism must serve the PAX card).
- PAX card list and classes: `docs/PAX_COVERAGE.md`, `assets/config/pax.json`.
- Use `graphify query` / `graphify affected` for "what reads X", then confirm in files.

## Steps

1. For each category in PAX (public/secret objectives, technologies incl. unit upgrades, units/mechs, leaders
   — agents/commanders/heroes incl. unlock conditions, breakthroughs, promissory notes, action cards, exploration,
   plot cards, agendas incl. Political Secret, relics):
   - **Attachment:** how the official behaviour is attached — hook (`register_*` keyed by source), effect/inputs/
     ability registry, evaluator/table keyed by id, `if id == ...` / name checks, hardcoded constants, values read
     from data fields (`StaticDataRegistry` / catalog), frontend logic keyed by id.
   - **Gate:** does `variant_active` / `variant_replaced` cover it in PAX (is the category in
     `_SOURCE_CATEGORY`; are non-hook paths gated at all)? Verify with a small script on a PAX registry where cheap
     (e.g. which official hooks/evaluators are still live for replaced ids).
   - **Numbers:** read from data or hardcoded? List the hardcoded ones (file:line).
   - **Other consumers:** web-data producers, bot (`src/engine/`), frontend keyed by id — would they show/use
     official values in PAX?
2. Write `docs/plans/pax-foundation-audit.md` (English): one matrix (category × attachment / gated? / numbers
   source / consumers / risk), then a list of every "silent official logic under PAX text" path with file:line,
   then a proposal: what one foundation fix must do so a PAX game never runs official logic for a replaced card
   (gate coverage for non-hook paths, numbers-from-data rule, a catalogue-wide guard test, coverage-report status).
   Mark each proposal item with an estimated size (S/M/L).
3. Note which categories are already safe, so stage tickets can rely on them.

## Done when

- `docs/plans/pax-foundation-audit.md` exists with the matrix, the path list (file:line) and the proposal.
- No file outside that doc and this ticket changes.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git status --short
```

## Out of scope

- Any code, test, asset or rules change. Other builders run T-0092 (objectives/jolnar/pax_coverage) and later
  T-0091 (Alliance) — read their files, never edit them.

## Result

- Changed files: `docs/plans/pax-foundation-audit.md` (new), this ticket. No code, test or asset file edited.
- QA: `uv run pytest -q tests/test_tickets.py` -> `3 passed in 0.23s`. `git status --short` shows only the new
  audit doc and this ticket from me (plus the other builder's pre-existing T-0091/T-0092 changes).
- Skipped: none. No backend/frontend test was relevant to a docs-only audit; the live PAX registry checks were
  run with throwaway `uv run python -` stdin scripts and left no files.
- Top 5 risks (full detail in `docs/plans/pax-foundation-audit.md`):
  1. Objectives: 41/45 PAX objectives still use official evaluators; 30 change a digit but T-0092 covers only
     11, the other 19 read `THRESHOLDS` (`objective_progress.py:46-64`), `fc` (`:85-86`) or `_DYP_SHIPS`
     (`objective_events.py:54`).
  2. Plots: all 5 Black Spectrum plots run official Firmament/Obsidian hooks with no `covers`
     (`firmament.py:403-650`), while the PAX texts change capture/destroy/tech/relic/strategic-action semantics.
  3. Leaders: 9 id-keyed unlock predicates (`leaders.py:54-139`) and the `unlocks:muaatcommander` event hook
     (`muaat.py:499-507`) bypass the gate; Ghost, L1Z1X and Muaat PAX unlock texts already differ.
  4. Side registries are ungated: faction blockers/window uses/hold responses, cooperative pulls, promissory-note
     conditions, relic blocker/agent/on-lost (`faction_components.py:59-68`, `cooperative.py:113-114`,
     `promissory_play.py:62-89`, `relic_actions.py:29-49`, `relics.py:27`).
  5. Reports/UI say "text-only" while official logic runs (`variants.py:888-916`); DMZ still resolves the official
     attach (`exploration.py:631-655`) and `covered_components` marks replaced cards implemented
     (`rules_hooks.py:1105-1109`).
- Proposed fix (sizes): F1 one non-hook gate helper S; F2 gate all side registries M; F3 objective variant
  evaluator/threshold/event mechanism L; F4 plot registry M; F5 numbers-from-data guard M; F6 catalogue-wide
  guard test M; F7 truthful coverage/UI status S; F8 `inherit_official` rollout L (per-card stage tickets).
- Open questions: whether "manual" is an acceptable PAX fallback during P2-P7 (R67.8 point 7 says the PAX version
  is never played before PAX 1.0 is finished); Alliance remains T-0091.


Orchestrator 2026-12-05: the open question is answered by the user's decision (R67 §67.8 point 7) — PAX is not played before PAX 1.0, so no manual fallback; until a card is coded the gate disables official logic for it (inert, `text-only`), never runs it under PAX text.
