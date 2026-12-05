---
id: T-0108
title: Code the 16 text-only PAX public objectives
status: in-progress
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the 16 changed Black Spectrum public objectives score by their PAX text: the progress bar, the
"can score" highlight, the 422 on an illegal score and the bot value all follow the PAX condition, while an
official game keeps the official cards exactly as today.

## Context

- Cards (all `public_objectives`, `docs/PAX_COVERAGE.md` P3): bsp_become_legend, bsp_command_armada,
  bsp_control_borderlands, bsp_develop, bsp_diversify, bsp_engineer_marvel, bsp_expand_borders, bsp_deep_space,
  bsp_intimidate, bsp_make_history, bsp_master_science, bsp_vast_territories, bsp_outer_rim, bsp_raise_fleet,
  bsp_revolutionize, bsp_subdue. Card text: `assets/data/public_objectives/black_spectrum.json` (PAX) vs the official file.
- Rules: `docs/rules/R67.md` §67.8 (7-point finished card), §67.8 "Interim state"; `docs/rules/R41.md`.
  Rulings: `docs/rules_tirules/C_objectives.md`, `R_objective_cards.md`, `R_fracture.md` (all Fracture systems
  are edge-of-board, lines 17-18), `R_neighbors.md`.
- Single gate: `src/core/objective_progress.py` `logic_for` / `is_coded` (~243-272) and
  `declare_variant_objective` (~118). Use a **full** PAX logic per card, not `inherit_official`
  (`_combined_logic` ~195-215 would add the official condition).
- Rulings report (2026-12-05) — reusable predicates per card: `_p_legendary_or_anomaly` (~525, Mecatol hardcoded
  ~533) for become_legend / make_history (PAX: no Mecatol, non-home, 5 / 3 systems); `_p_max_fleet` (~727) for
  command_armada (9, non-home); `_p_edge` (~521) + `fracture.is_fracture_position` (`fracture.py:101`) for
  control_borderlands / outer_rim (outer_rim also "no other players' units", `units_in` ~404);
  `_p_no_planet_systems` (~723) for deep_space / vast_territories; `_p_non_home_planets` (~576) for expand_borders
  (7, outside Fracture) / subdue (outside Fracture and home); `_p_intimidate` (~588) + non-Fracture;
  `_p_engineer` (~719) + `_p_next_to_home` (~831) for engineer_marvel; `non_fighter_ships_in` (~418) for the
  compound raise_fleet; comparison loop `_p_push_boundaries` (~509-518), `View.ready_planets` (~492),
  `_p_neighbours` (~945) + `neighbors.neighbors_by_player` (`neighbors.py:113`) for develop / master_science /
  revolutionize; diversify is a **spend**: a new planet-exhaust payment kind in `src/core/objective_payment.py`
  (~76-103, ~233-258), `trait_count` (~438), `_p_tech_skips` (~580).
- Build shared predicates once (`not_fracture`, `non_home`, `no_other_units`, `beats_n_neighbours(value_fn, n)`),
  cards only use them.
- "Home system" (user decision 2026-12-05 pending a shared mechanic): use the existing per-player home helper
  (`board_graph.home_positions_by_player`). T-0113 adds the Space Dock II "treat as home" choice to that central
  point later — do not build it here.
- Known stale R text to fix in this ticket: `docs/rules/R41.md:47` says coexistence and Mirage/Nano-Forge are
  omitted (they are implemented, `objective_progress.py:515`, `:529-533`); add a PAX note to R41 that replaced
  objectives follow R67.
- Guard tables: `tests/test_pax_literal_guard.py` (~1712-1755 occurrence table) and
  `tests/test_pax_gate_objectives.py`; test kit `tests/pax_kit.py`, recipe `docs/WARIANTY.md` "Testing a PAX card".
- **Gap policy (user decision 2026-12-05):** when the PAX text is silent, use the closest official rule or the
  ruling of the official version of that card, and record every such choice in `## Decisions for review` below
  (card, question, choice, source). Do not block on these. Block only when there is no reasonable official analogue.
  Readings already decided by the orchestrator (record them too):
  - develop / revolutionize "than each of 2 of your neighbors": at least 2 neighbours are each beaten individually.
  - master_science "more readied planets than the combined total of 2 of your neighbors": there exist 2 neighbours
    whose readied planets summed are fewer than yours; readied = not exhausted.
  - engineer_marvel "adjacent to Mecatol Rex" = adjacent to the Mecatol Rex system; an eliminated player has no home.
  - Fracture planets do not count for "outside of The Fracture".

## Steps

1. `src/core/objective_progress.py` — shared predicates, then one PAX declaration per card.
2. `src/core/objective_payment.py` — planet-exhaust payment kind for bsp_diversify (status-phase spend, picked by
   the player; auto allowed only for the spend itself).
3. `tests/test_pax_objectives_public.py` (new) — one `PaxCardCase` per card (official vs PAX run) plus for every
   card a met / almost met / not met case (plan P3 condition).
4. Update `tests/test_pax_literal_guard.py` / `tests/test_pax_gate_objectives.py` tables for the 16 cards.
5. `docs/rules/R41.md` fixes above; `docs/rules/R67.md` only if a decision changes its text.
6. At the end: `uv run python -m src.audit.pax_coverage --write` must show the 16 as `coded`.

## Done when

- All 16 cards `coded` in `docs/PAX_COVERAGE.md`; each has a passing `PaxCardCase` and met/almost/not-met tests.
- Official objective tests unchanged and green (`tests/test_objective_progress.py`, `tests/test_objective_rulings.py`).
- `## Decisions for review` lists every gap choice.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_objectives_public.py tests/test_objective_progress.py tests/test_objective_rulings.py tests/test_pax_gate_objectives.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes: another builder may be working on technologies (T-0110..T-0113) at the same time. A failure inside
their files is not yours — note it in `## Result`. Commit (user decision 2026-12-05): after green QA commit **only
this ticket's files** locally with an English message; do not stage `docs/PAX_COVERAGE.md` (the orchestrator
regenerates it), stage `tests/test_pax_literal_guard.py` only if `git diff` shows nothing but your hunks.
Never push.

## Out of scope

- Secret objectives (T-0109), technologies, the Space Dock II home choice (T-0113), frontend.
- `docs/ANIMATIONS_PLAN.md`, `tmp_cmd_scan*.py`.

## Decisions for review

The PAX texts are in `assets/data/public_objectives/black_spectrum.json`; every threshold below is
the number the PAX text itself states. The official condition is never inherited (`inherit_official`
is not used).

| Card | Question the text leaves open | Choice | Source |
|---|---|---|---|
| become_legend, make_history | Meaning of "non-home systems" | no player's home system (eliminated players included); Mecatol Rex alone no longer counts, only legendary planets/anomalies | `C_objectives` become-a-legend 1-4 / make-history 1-4; official Expand Borders/Subdue rulings for "non-home" |
| command_armada | "1 non-home system"; the PAX number | any player's home excluded; 9 (official 8) | PAX text; `C_objectives` command-an-armada |
| control_borderlands, outer_rim, deep_space, vast_territories | "non-Fracture systems" | positions `frac1..frac7` never count, even though they are edge-of-board | `R_fracture` notes 17-18; `fracture.is_fracture_position` |
| outer_rim | "do not contain other players' units" | only seated players' units disqualify; neutral units are not a player | R_neutral_units; `units_in` per player |
| develop, revolutionize | "more … than each of 2 of your neighbors" | at least 2 neighbours are each beaten individually: my value strictly greater than that neighbour's value | orchestrator decision 2026-12-05 |
| master_science | "combined total of 2 of your neighbors" | there exist 2 neighbours whose readied planets summed are fewer than mine; readied = controlled and not exhausted | orchestrator decision 2026-12-05; `View.ready_planets` |
| engineer_marvel | "adjacent to Mecatol Rex or another player's home system" | the ship must be in a system adjacent to the Mecatol Rex system or another player's home; an eliminated player has no home | orchestrator decision 2026-12-05; `R_elimination` |
| expand_borders, subdue | "outside of The Fracture and your home system" | only the scoring player's home is excluded; other players' home planets count. (Official cards say "non-home systems" = no home at all.) | PAX wording; diverge consciously from `C_objectives` expand-borders 1 / subdue-the-galaxy 1 |
| raise_fleet | "2 non-home systems and 1 other system that is not your home system" | the third system is distinct from the two; it may be another player's home | PAX wording |
| diversify | "1 additional planet that has a technology specialty" | the specialty planet is a fourth, different planet (not one of the three trait planets); traits come from planet + attachments like `trait_count`; only controlled, ready planets, no ocean/relic pseudo-planets | PAX text; `R_objective_cards`; `core/exhaust.py` |
| diversify | payment mechanism | new `planet_traits` kind: exhaust exactly 4 planets, auto-pick allowed only for that spend, explicit choice validated | R67 §67.8 point 7; ticket step 2 |
| all 16 | thresholds | fixed from the PAX card text in `objective_progress._PAX_OBJECTIVES` (not parsed from digits; several texts have several numbers) | `assets/data/public_objectives/black_spectrum.json` |

Frontend note (out of scope): `ObjectiveSpendForm` has no `planet_traits` branch yet; a PAX game is
not playable before the PAX 1.0 completion, so the spend is reachable through `ObjectivePayment`
today and the UI follows in the frontend ticket.
