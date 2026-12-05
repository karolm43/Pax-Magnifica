---
id: T-0108
title: Code the 16 text-only PAX public objectives
status: done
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
| outer_rim | "do not contain other players' units" | neutral units count as another player's units (there is no neutral player) | `R_neutral_units` notes/19; `NEUTRAL_PLAYER_ID` in `units_in` |
| develop, revolutionize | "more … than each of 2 of your neighbors" | at least 2 neighbours are each beaten individually: my value strictly greater than that neighbour's value | orchestrator decision 2026-12-05 |
| master_science | "combined total of 2 of your neighbors" | there exist 2 neighbours whose readied planets summed are fewer than mine; readied = controlled and not exhausted. Coexistence counts as control for scoring; ocean cards are not planets | orchestrator decision 2026-12-05; `R_coexistence` notes/36; `R62.26`; `controlled_ready_planets(include_coexistence=True)` |
| engineer_marvel | "adjacent to Mecatol Rex or another player's home system" | the ship must be in a system adjacent to the Mecatol Rex system or another player's home; an eliminated player's home is still a home system | orchestrator decision 2026-12-05; `R_elimination` notes/35-36; `View.homes` |
| expand_borders, subdue | "outside of The Fracture and your home system" | only the scoring player's home is excluded; other players' home planets count. (Official cards say "non-home systems" = no home at all.) | **user decision 2026-12-05** (review item 8): the PAX text wins; diverge consciously from `C_objectives` expand-borders 1 / subdue-the-galaxy 1 |
| raise_fleet | "2 non-home systems and 1 other system that is not your home system" | the third system is distinct from the two; it may be another player's home | PAX wording |
| diversify | "1 additional planet that has a technology specialty" | the specialty planet is a fourth, different planet (not one of the three trait planets); traits come from planet + attachments like `trait_count`; only controlled, ready planets, no ocean/relic pseudo-planets | PAX text; `R_objective_cards`; `core/exhaust.py` |
| diversify | payment mechanism | new `planet_traits` kind: exhaust exactly 4 planets, auto-pick allowed only for that spend, explicit choice validated | R67 §67.8 point 7; ticket step 2 |
| all 16 | thresholds | read from the PAX card text through `card_amounts.single_number_from_text` for the 11 cards with exactly one number; `command_armada` ("9 … 1"), `diversify` (3 + 1), `engineer_marvel` (no number), `master_science` (comparison, the "2" is not the goal) and `raise_fleet` (2/2/5/1) keep an explicit goal | `assets/data/public_objectives/black_spectrum.json`; `core/card_amounts.py` |

Frontend note (out of scope): `ObjectiveSpendForm` has no `planet_traits` branch yet; a PAX game is
not playable before the PAX 1.0 completion, so the spend is reachable through `ObjectivePayment`
today and the UI follows in the frontend ticket.

## Result

Commit `79d2f4bf` (local only, not pushed): `PAX: code the 16 text-only public objectives`.

Changed files:

- `src/core/objective_progress.py` — shared PAX predicates (`_not_any_home`, `_not_my_home`,
  `_not_fracture`, `_no_other_players_units`, `_beats_n_neighbours`), 16 PAX evaluators and
  `_PAX_OBJECTIVES` declarations (full logic, no `inherit_official`); public helpers
  `controlled_ready_planets`, `planet_traits`, `has_tech_specialty`, `diversify_plan`.
- `src/core/objective_payment.py` — `planet_traits` spend kind: auto-pick, explicit-payment
  validation (4 distinct ready planets, 3 different traits + 1 other with a technology
  specialty), exhaust through `payment.apply_payment`, `spend_spec` data.
- `tests/test_pax_objectives_public.py` — new; 16 `PaxCardCase`s + met / almost-met / not-met per
  card + card-specific details (Mecatol/home/Fracture/eliminated home, diversify payment).
- `tests/test_pax_gate_objectives.py` — inert example simulated (all replaced public objectives
  are coded now); inherit example deletes the declaration; text-only probe moved to `btv`.
- `tests/test_pax_kit.py`, `tests/test_pax_coverage.py` — the "still text-only" probes moved from
  a public objective to the secret objective `btv`.
- `docs/rules/R41.md` — stale omissions removed; PAX objective note added.
- `docs/tickets/T-0108-pax-public-objectives.md` — this ticket + decisions.

Not staged, on purpose:

- `tests/test_pax_literal_guard.py` — our 16 count updates (2 -> 3) are correct locally, but the
  same file also carries T-0110's new `technologies_pax.py` block from the parallel lane, so the
  ticket rule ("stage only if the diff is nothing but your hunks") says leave it out.
- `docs/PAX_COVERAGE.md` — regenerated by the audit, orchestrator-owned.

QA (run in this session):

- During the batch — `uv run pytest -q tests/test_pax_objectives_public.py
  tests/test_objective_progress.py tests/test_objective_rulings.py
  tests/test_pax_gate_objectives.py tests/test_pax_literal_guard.py`: **183 passed**.
- Once at the end — `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`:
  **7920 passed, 112 skipped, 4 failed**. The 4 failures are not this ticket's files:
  - 3 × `tests/test_pax_catalogue_guard.py` on `technologies:gls` (T-0110's uncommitted
    `rules_hooks.py` / `space_cannon.py` / `hooks/technologies_pax.py`);
  - 1 × `tests/test_settle_label_classification.py` (`reaction_settings.py:54`
    `reaction-settings:strategy-window:` — untouched here).
- `uv run ruff check src tests`: 4 errors, all in T-0110's files
  (`src/core/hooks/technologies_pax.py` E501 ×3, `tests/test_pax_tech_generic_a.py` I001).
  Targeted `ruff check` on every file changed here: **clean**.
- `uv run mypy src tests`: **Success, 753 files**.
- `uv run python -m src.audit.pax_coverage --write`: wrote the report; all 16 rows show `coded`
  (summary `coded` = 38 includes 10 cards from the parallel technology lane).
  `docs/PAX_COVERAGE.md` was not staged.

Skipped: `tests/engine/` (per ticket); frontend QA (backend-only ticket, frontend out of scope,
the new spend kind has no UI branch yet).

Open questions:

- The frontend `ObjectiveSpendForm` needs a `planet_traits` branch when PAX objectives reach the
  frontend ticket; today the spend is reachable through `ObjectivePayment`.
- The `gls` guard failures and the settle-label failure belong to other lanes / the base tree and
  need their own tickets before a fully green run.

### Review fixes

Commit `96edca30` (local only, not pushed): `PAX objectives: fix review findings on homes, readied
planets and neutral units`.

- **1 (eliminated home):** `_pax_engineer_marvel` no longer filters eliminated players; `View.homes`
  already keeps their home (`R_elimination` notes/35-36). Test now expects the flagship next to an
  eliminated player's home to qualify.
- **2 (master_science):** uses `controlled_ready_planets(..., include_coexistence=True)` for the
  player and both neighbours — no ocean cards (R62.26), coexistence counts as control
  (`R_coexistence` notes/36). The helper gained an explicit `include_coexistence` flag so the
  diversify spend still requires real control. Added ocean-card and coexistence tests.
- **3 (outer_rim):** `_no_other_players_units` now counts `NEUTRAL_PLAYER_ID` units as another
  player's (`R_neutral_units` notes/19). Added a neutral-unit test.
- **4 (duplicates):** removed `_systems_with_units_where` (uses the existing `_systems_with_units`),
  removed `_DIVERSIFY_TRAITS` (uses `_TRAITS`), and `_p_tech_skips` now calls the shared
  `has_tech_specialty` instead of an inline copy.
- **5 (thresholds):** new `card_amounts.single_number_from_text`; 11 of the 16 PAX public
  objectives read their goal from the PAX card text. `command_armada` (9 … 1), `diversify` (3 + 1),
  `engineer_marvel` (no number), `master_science` (comparison) and `raise_fleet` (2/2/5/1) keep an
  explicit goal. Added a test over the 11 text-driven cards.
- **8 (user decision, kept):** *Expand Borders* / *Subdue the Galaxy* exclude only the scoring
  player's own home and The Fracture; other players' home planets count. Cited in `docs/rules/R41.md`
  and in the Decisions table.
- **T-0109 secret objectives check:** `te` already uses `View.other_homes()`, which includes an
  eliminated player's home (now pinned by a test). `eh`/`hrm` shared the same "your home system"
  reading and used `View.in_non_home` (any home); changed `_pax_non_home_value` to exclude only the
  player's own home and added one test per card. `gamf`/`mtm` already use `_not_my_home`; `btgk` has
  no home condition; none of them touch readied planets or "other players' units", so findings 1-3
  do not apply there.

QA after the fixes:

- `uv run pytest -q tests/test_pax_objectives_public.py tests/test_pax_objectives_secret.py
  tests/test_objective_progress.py tests/test_objective_rulings.py tests/test_pax_gate_objectives.py`:
  **252 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`: **8033 passed, 112 skipped,
  1 failed** — only `tests/test_settle_label_classification.py`
  (`reaction_settings.py:54`, foreign, untouched).
- `uv run ruff check src tests`: **All checks passed**.
- `uv run mypy src tests`: **Success, 754 source files**.

Not committed here: `tests/test_pax_literal_guard.py` (still carries the T-0110/T-0111 hunks) and
`docs/PAX_COVERAGE.md` (orchestrator-owned).

## Review findings (reviewer 2026-12-05, fix after T-0109 lands — same file)

1. Medium: `_pax_engineer_marvel` drops an eliminated player's home; `R_elimination.md:35-36` says it stays a home
   system, incl. "another player's home system". Fix code + test + the Decisions row.
2. Medium: `master_science` uses `View.ready_planets()` (adds ocean cards, ignores coexistence); `R62.md:410`
   and `R_coexistence.md:36` — use `controlled_ready_planets`.
3. Medium: `outer_rim` `_no_other_players_units` ignores neutral units; `R_neutral_units.md:19` counts them as
   another player's. Fix code + test + Decisions row.
4. Low: duplicated helpers (`_systems_with_units_where` = `_systems_with_units`; `_DIVERSIFY_TRAITS` =
   `_TRAITS`; `has_tech_specialty` = inline `has_skip`) — keep one each.
5. Low: thresholds restated in `_PAX_OBJECTIVES`; read from card text via `card_amounts` where the parser covers it.
6. Low: `tests/test_pax_literal_guard.py` count bump not committed (shared with T-0110) — orchestrator commits it.
7. Low: `planet_traits` spend has no API test / UI branch — follow-up in QUEUE.md.
8. Decided by the user (2026-12-05): expand_borders / subdue follow the PAX text — only YOUR home system and The
   Fracture are excluded; other players' home planets count. Keep the code; cite this decision in R41 / R67.
