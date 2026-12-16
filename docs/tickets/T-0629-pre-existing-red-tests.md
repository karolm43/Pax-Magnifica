---
id: T-0629
title: Pre-existing red tests fixed - lobby join in test_presence, emelpar literal guard, plus whatever else the backend suite shows
status: done
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

The backend suite (without `tests/engine`) is fully green again, so every later ticket's QA means something.

## Context

Confirmed failures on `193be166` (director, 2026-12-16):

- `tests/test_presence.py:437` `test_a_lobby_member_without_a_seat_relays_nothing` - `POST /lobby/join` returns 409
  "The game has already started - joining the lobby is closed". The test builds a started game (`_seats`) and then
  joins the lobby; the 409 guard came with the lobby work (T-0595 / T-0599 area, `src/api/lobby_draft.py`,
  `src/api/routers/network.py`). Decide which side is stale: the product rule "no lobby join after start" is
  intended (keep it) - so the test must reach the "member without a seat" state another way (spectator/watch path or
  joining before the start). Do not weaken the 409.
- `tests/test_pax_literal_guard.py:3425` `test_every_occurrence_is_classified_with_its_count` - two unclassified
  reads of `"emelpar"` in `src/core/milty_slices.py` (`:48` `_EMELPAR_ID`, `:444` in `_legendary_bonus`). Milty slice
  valuation is a draft-quality heuristic, not a PAX behaviour check: classify both in `_ALLOWED` with the class the
  guard uses for non-behaviour reads (T-0107 explains the classes; read the guard's docstring). If the guard's classes
  do not fit, set `status: blocked` with `## Question`.
- Handoff also lists a "PAX badge uncharted_space" failure (exact test unknown). Run the suite below to find it and
  any other red test.

## Steps

1. Run `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` once; list every failure in `## Result`.
2. Fix the two confirmed failures as described (test side / `_ALLOWED` entry).
3. For each other failure: fix it if the cause is a stale test expectation or a missing classification; if it is a
   real product bug or needs a rule, do not fix - write it under `## Question` with `status: blocked` after the rest
   is done.

## Done when

- The suite above is green, or every remaining failure is listed with its cause under `## Question`.

## QA

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- `tests/engine/`, frontend, the lobby join rule itself.

## Result

First full run (`uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`): 5 failed, 11328 passed, 112 skipped.
Failures found and handled:

- `tests/test_presence.py:437` `test_a_lobby_member_without_a_seat_relays_nothing` - stale test: `_seats` starts a game (`game_started`), so `POST /lobby/join` correctly returns 409. Test now uses the watch path (`POST /lobby/watch`, renamed `test_a_spectator_without_a_seat_relays_nothing`); the 409 rule is untouched.
- `tests/test_pax_literal_guard.py:3425` `test_every_occurrence_is_classified_with_its_count` - missing classification: two `"emelpar"` reads in `src/core/milty_slices.py` (`<module>` `_EMELPAR_ID`, `_legendary_bonus`) are slice-valuation lookups, classified as `display` in `_ALLOWED`.
- `tests/test_pax_no_mod_names.py:99` `test_every_pax_source_carries_the_pax_badge` - T-0550 added `uncharted_space` cards without a badge. Added `"uncharted_space": "PAX"` to `assets/config/pax.json` badges; updated the two exact badge expectations in `tests/test_variants.py` and `tests/test_pax_content_set.py`.
- `tests/test_tickets.py:217` `test_tickets_follow_the_contract` - T-0623..T-0628 ticket files are UTF-8 with BOM (written by Windows tooling), so the guard saw `\ufeff---` on line 1. Guard now reads with `utf-8-sig`; the six ticket files were not edited.
- `tests/test_pax_agendas_2.py:1948` `test_ixthian_disaster_neighbour_losses_all_at_once` (and later `tests/test_pax_agendas_3.py:780` `test_nexus_sovereignty_blocks_wormholes_in_the_nexus_until_ignored`) - order-dependent test pollution: a leaked module-scoped `AppContext` grid provider evaluates `AppContext.current_grid -> AppContext.registry`, rebinding `rules_hooks` to the official registry and undoing a PAX `BoundRegistry`. `tests/pax_kit.py::bound_map_grid` now captures `grid_provider()` (never calls the old provider) and restores it; `tests/conftest.py::_restore_global_grid_provider` wraps any inherited provider so evaluating it restores the test's bound registry.

Also fixed in `tests/test_legendary_planets.py` (pre-existing mypy errors surfaced by the ticket QA): `lambda: None` provider -> `None`, and return annotation `-> PendingOffer` on `_tarrock_return_offer`.
Changed files: `assets/config/pax.json`, `tests/conftest.py`, `tests/pax_kit.py`, `tests/test_legendary_planets.py`, `tests/test_pax_content_set.py`, `tests/test_pax_literal_guard.py`, `tests/test_presence.py`, `tests/test_tickets.py`, `tests/test_variants.py`.
Other dirty files in the tree (T-0596, `frontend/src/**`) belong to another session and were not touched.

QA:
- `uv run pytest -q tests/test_presence.py tests/test_pax_literal_guard.py tests/test_pax_no_mod_names.py tests/test_variants.py tests/test_pax_content_set.py tests/test_tickets.py tests/test_pax_agendas_2.py tests/test_pax_agendas_3.py tests/test_legendary_planets.py` -> 320 passed.
- `uv run pytest -q tests/test_legendary_planets.py` -> 62 passed.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` -> 11333 passed, 112 skipped in 324.81s, exit 0 (hypothesis `gc_callback` printed a shutdown `PytestUnraisableExceptionWarning`/KeyboardInterrupt on stderr; pytest still exited 0).
- `uv run ruff check src tests` -> All checks passed.
- `uv run mypy src tests` -> Success: no issues found in 861 source files.
- Skipped: `tests/engine/` (excluded by ticket QA; slow simulation), frontend (out of scope).

### Anti-vacuity

- PAX badge: removed `"uncharted_space"` from `assets/config/pax.json` -> `test_pax_no_mod_names.py:99`, `test_variants.py:57`, `test_pax_content_set.py:249` all failed (`uncharted_space` extra/missing); restored -> green (320 passed targeted).
- Ticket guard encoding: reverted `_split_frontmatter` to `utf-8` -> `test_tickets.py:217` failed on T-0623..T-0628 (`frontmatter must start on line 1`); restored -> green.
- Registry/grid isolation: temporary check `tests/test_tmp_t0629_check.py` (module-scoped leaked provider rebinding official) with the conftest wrapper disabled failed `assert rules_hooks.bound_registry() is pax`; wrapper enabled -> passed; temp file deleted. Full-suite evidence: ixthian failed at `test_pax_agendas_2.py:1948` (roll 6 with `hitsOn: 6` instead of PAX 7) before the pax_kit/conftest fix, green after; Nexus failed at `test_pax_agendas_3.py:780` before the conftest fix, green after.
- Presence and literal-guard changes are test/allowlist fixes (no product behaviour changed): the pre-fix red runs are the failing assertions `test_presence.py:437` (409 vs 200) and `test_pax_literal_guard.py:3425` (two unclassified `emelpar` reads); both green after.
- Open questions: none.
