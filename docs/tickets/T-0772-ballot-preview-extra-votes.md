---
id: T-0772
title: Ballot preview counts conditional extra votes (Argent Zeal, Hacan Gila, Keleres Archon, Shard of the Throne)
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

The agenda panel's "available" vote count and ballot preview include the extra votes a player really gets when
they vote (for example Argent Zeal), instead of showing 0 extra votes for every source that needs at least one
ordinary vote.

## Context

- Source: director audit 2026-12-19 (`ponytail-audit` of `agenda_phase.py`), finding 5; re-read by the
  director in the code.
- `src/api/web_agenda.py:203` calls `agenda_phase.extra_votes(state, registry, pid)` with the default
  `base_votes=0` (`src/core/agenda_phase.py:586-605`). The vote modifiers return 0 when `base_votes <= 0`
  (Argent Zeal `src/core/hooks/factions/argent.py:149-153`, Hacan Gila `hacan.py:432-439`, Keleres Archon
  `keleres.py:953-958`, Shard of the Throne `src/core/hooks/relics_passive.py:174-179`;
  `tests/factions/test_argent.py:121-123` shows base 2 -> 3, base 0 -> 0). `votes_cast` passes the real base
  (`agenda_phase.py:908`).
- Frontend reads `voter.extra` as additive (`frontend/src/domains/agenda/agendaView.ts:54, 170, 175`); no
  frontend change in this ticket.
- Rule: no new rule - the preview must equal what `cast_vote` would add for the same base.

## Steps

1. `src/api/web_agenda.py` - pass `base_votes=ready` (the ready influence already computed at `:198`) to
   `extra_votes`; with `ready == 0` the extra stays 0 (no ordinary votes -> no conditional extra).
2. Test in `tests/rulings_general/test_rulings_agenda_phase.py` (already uses `build_agenda_payload`): an Argent
   player with a ready planet -> payload `extra` equals `extra_votes(..., base_votes=ready)` and is > 0; with
   all planets exhausted -> 0.

## Done when

- The test fails with Step 1 reverted and passes with it (anti-vacuity in `## Result`).
- Existing payload tests stay green.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_agenda_phase.py tests/rulings_general/test_rulings_agendas_voting.py tests/factions/test_argent.py
uv run pytest -q -n auto -k "agenda_payload or web_agenda or build_agenda" tests --ignore=tests/engine
uv run ruff check src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py
uv run mypy src/api/web_agenda.py tests/rulings_general/test_rulings_agenda_phase.py
```

## Out of scope

- `src/core/agenda_phase.py` (T-0770, T-0771, T-0780..T-0782), `frontend/**`.
- Predictive Intelligence in the preview (already a separate payload field).
