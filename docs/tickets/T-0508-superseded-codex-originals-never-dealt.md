---
id: T-0508
title: Technologies replaced by a Codex Omega version never enter a game; drop the two xfails
status: open
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

Codex Omega cards replace their originals (Magen Defense Grid -> Magen Defense Grid Omega, X-89 Bacterial Weapon ->
X-89 Omega). A player must never be able to research the old text in a game where the Codex is enabled (it always is,
`AGENTS.md`). Two tests are still marked "expected to fail" for the old cards because the original ids remain
reachable through an older deck list. After this ticket the originals cannot be researched, owned or offered in any
game, and the two xfail tests become plain tests that prove exactly that.

## Context

- xfails: `tests/factions/test_flows_generic_tech.py:402-416` (`test_magen_omega_literal_card_offers_a_hit`, owns
  `md_c1`) and `:419-470` (`test_x89_omega_literal_card_destroys_infantry_after_bombardment`). Reason string: "superseded
  by codex4 ...; excluded from technology.generic_pool - sweep should exclude superseded ids".
- History: T-0432 (finding), T-0451 (sweep half done; "cards remain reachable via the old PoK deck",
  `docs/tickets/T-0451-*.md:20-23`), T-0352 / T-0406 (`superseded` verdict).
- Supersession source: `rules_hooks.superseded_components()` (used by `src/audit/compliance_sweep.py:1170`);
  research pool: `technology.generic_pool` (`rg -n "def generic_pool|superseded" src/core`).
- Every path a technology reaches a player: research (`src/core/technology*.py`), the tech deck / web-data tech list
  (`src/api/web_data.py`), God-Mode excluded (bypasses validation by design), faction starting techs, Valefar / Nekro
  copies, agendas or relics that grant a named tech. Find each with `rg -n "md_c1|x89\b|\"x89\"" src assets/data`.

## Steps

1. Find every non-God-Mode path that can give a player a superseded original; filter superseded ids out at the one
   central point (`HOOK-CANDIDATE` comment if a second place is unavoidable).
2. `tests/factions/test_flows_generic_tech.py` - replace both xfails with tests that the original id is not
   researchable / not offered / not in the web-data tech list, and that the Omega version is.
3. Re-run the compliance sweep; superseded ids must not appear as untested or broken.

## Done when

- No game path gives `md_c1` / `x89` (or any other superseded original) to a player; tests prove it.
- No `xfail` left in `tests/factions/test_flows_generic_tech.py`.
- GATE row B unchanged or better.

## QA

```bash
uv run pytest -q tests/factions/test_flows_generic_tech.py tests/test_technology*.py tests/test_web_data.py tests/test_compliance_sweep.py
uv run ruff check src/core tests/factions/test_flows_generic_tech.py
uv run mypy src/core tests/factions/test_flows_generic_tech.py
uv run python -m src.audit.gate --write
```

## Out of scope

- God-Mode (`core/board_edit.*`), PAX variants of these cards, Codex texts in `assets/`.
