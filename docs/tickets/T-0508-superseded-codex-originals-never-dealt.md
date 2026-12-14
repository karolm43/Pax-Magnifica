---
id: T-0508
title: Technologies replaced by a Codex Omega version never enter a game; drop the two xfails
status: done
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

## Result

Changed files:

- `src/core/technology.py` - ONE central filter: `superseded_technology_ids()` /
  `is_superseded_technology()` read the ids from `rules_hooks.superseded_components()`
  (the `declare_superseded` data owned by the winning-version hooks; no hardcoded id
  list). Applied at every entry point in the module: `generic_pool` (superseded ids
  skipped even though the PoK decks in `assets/` still list `md_c1`/`x89`, also
  filtered from `faction_techs`), `grant_technology` (the central gain function -
  research, agendas, relics and faction grants all funnel through it), plus
  `add_setup_technologies`, `assimilate`, `replace_technology` and `flip_technology`.
  Each raises `ValueError("... replaced by a newer printing ...")` before mutating.
  HOOK-CANDIDATE noted in the docstring: `faction_setup.resolve_starting_tech` builds
  starting hands straight from faction data; verified no faction (official or PAX)
  lists a superseded id in `starting_tech`/`starting_tech_options`/`faction_tech`
  today, and a unit test guards that, so no second filter was needed there.
  God-Mode untouched (bypasses validation by design, out of scope).
- `tests/factions/test_flows_generic_tech.py` - both xfails removed; replaced by
  `test_superseded_magen_originals_are_never_dealt` and
  `test_superseded_x89_originals_are_never_dealt`: against a real Flow game they
  derive the superseded originals from the declarations and prove each original is
  absent from `generic_pool`, absent from `tree_view` (the research-window list),
  absent from the web-data player tech lists, not researchable (`plan_research`)
  and not gainable (`gain_technology`/`grant_technology`), while the winner
  (`md` / `x89c4`) is in the pool/tree and gains normally. Winner combat effects
  stay covered by the sibling tests (`technologies:md`, `technologies:x89c4`).
  No `xfail` remains in the file.
- `tests/test_technology.py` - `test_superseded_technologies_never_enter_a_game`
  (parametrised by the declared superseded set: grant, setup, Valefar assimilate,
  Radical replace and flip all refuse the original and leave state untouched; the
  winner grants normally) and `test_no_faction_starts_with_a_superseded_technology`.

QA (all run in this session):

- `uv run pytest -q tests/factions/test_flows_generic_tech.py tests/test_technology*.py
  tests/test_web_data.py tests/test_compliance_sweep.py` — note: PowerShell does not
  expand `tests/test_technology*.py`, so the glob was expanded by hand to
  `test_technologies_{actions,combat,general,passive,review,smoke}.py` + `test_technology.py`:
  **341 passed**.
- Extra regression spot-checks on the touched entry points: nekro/valefar/propagation
  selection (28 passed) and central tech cards / triggers tech selection (5 passed).
- `uv run ruff check src/core tests/factions/test_flows_generic_tech.py tests/test_technology.py`
  — no issues.
- `uv run mypy src/core tests/factions/test_flows_generic_tech.py tests/test_technology.py`
  — success, 285 source files.
- `uv run python -m src.audit.gate --write` — exit 0; GATE row B unchanged: GREEN
  (broken 0, untested 0 in both sets); `docs/audit/GATE.md` content unchanged by the run.
- Skipped: full suite (not in the ticket QA; targeted commands above cover every
  touched entry point), frontend checks (no frontend change in this ticket).

### Anti-vacuity

Temporarily disabled the production filter by editing only `src/core/technology.py`
(`is_superseded_technology` returned `False`), ran the new tests, then restored the
change and re-ran green:

- Disabled run: `3 failed` — `test_superseded_technologies_never_enter_a_game`,
  `test_superseded_magen_originals_are_never_dealt`,
  `test_superseded_x89_originals_are_never_dealt`; failing assertion e.g.
  `tests/factions/test_flows_generic_tech.py:452`:
  `with pytest.raises(ValueError, match="replaced by a newer printing")` →
  `Failed: DID NOT RAISE ValueError` (the superseded original was granted).
- Restored run: the same tests green as part of the 341-test QA run above.
- Note: the pool/tree absence assertions also pass without the new superseded skip in
  `generic_pool`, because the pre-existing source-rank best-version pick already
  excluded these printings; the new explicit filter makes the exclusion independent
  of deck contents/source ranks, and the grant/setup/assimilate/replace/flip refusals
  are what the anti-vacuity run proves.

Open questions: none. Residual (documented HOOK-CANDIDATE, not a leak today):
`faction_setup.resolve_starting_tech` has no superseded filter; guarded by
`test_no_faction_starts_with_a_superseded_technology`.
