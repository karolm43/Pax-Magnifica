---
id: T-0109
title: Code the 18 PAX secret objectives
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game all 18 Black Spectrum secret objectives score by their PAX text — status-phase ones show progress
and can be scored only when met, action-phase ones (combat, agenda) are offered at the right moment — while an
official game keeps the official secrets exactly as today.

## Context

- Cards (`secret_objectives`, `docs/PAX_COVERAGE.md` P3): bsp_ans, bsp_btgk, bsp_btv, bsp_dyp, bsp_dp, bsp_eh,
  bsp_fc, bsp_fwm, bsp_gamf, bsp_hrm, bsp_lsc, bsp_mlp, bsp_mtm, bsp_sai, bsp_sar, bsp_sb, bsp_te, bsp_uf.
  Card text: `assets/data/secret_objectives/black_spectrum.json` vs `secret_objectives.json`.
- Rules: `docs/rules/R67.md` §67.8; `docs/rules/R41.md`. Rulings: `docs/rules_tirules/C_objectives.md`,
  `R_objective_cards.md`, `R_neighbors.md`, `R_synergy*.md`.
- Gate: `src/core/objective_progress.py` `declare_variant_objective` (~118), `logic_for`/`is_coded` (~243-272). Use
  a **full** PAX logic, never `inherit_official` (`_combined_logic` ~195-215 adds the official condition).
  Event-scored secrets: `src/core/objective_events.py` (`on_combat_end` ~425-448, `_dyp_ships` ~410, module
  constants `_DYP_SHIPS` / `_DICTATE_LAWS` ~54-55 — make them per-variant values, not new literals),
  `on_laws_changed` (~584-595), callers `src/core/agenda_phase.py:725` (law resolved) / `:899` (agenda start).
- Rulings report (2026-12-05), per card: ans = `_p_faction_techs` (~900) + `View.color_counts` (~464) +
  `planet_stats.py:148-165` (2 planets whose specialty matches a colour of those faction techs); btgk =
  `_p_both_wormholes` (~909, alpha and beta ships in **different** systems); eh / hrm = `_p_influence_sum` (~820) /
  `_p_resource_sum` (~816) + `View.in_non_home` (~450); fc = `_p_neighbours` (~945) + 2 neighbours that are not
  neighbours of each other; fwm = 3 docks in pairwise non-adjacent systems (`_p_space_docks` ~882 loses
  positions); gamf = dreadnoughts in 5 distinct non-home systems; lsc = each of 3 systems adjacent to a
  **different** anomaly (a matching); mlp = `_p_same_color_techs` (~865) + a planet with that colour specialty;
  mtm = mechs in 4 distinct non-home systems; sai = 2 legendary non-home; sb = notes from 2 different players
  (`other_players_notes` ~348, `_note_owner` ~300); te = 3+ non-fighter ships in one system next to a home
  (`_p_next_to_home` ~831); btv = space combat only + 3+ ground forces in the space area; dyp = must win + 5
  non-fighter ships at combat end; sar = loser's VP > winner's (no tie); uf = win + flagship + 3 fighters in the
  active system; dp = a For outcome of a law resolved and it is the 3rd+ law; no agenda-start offer.
- Stale R text to fix here: `docs/rules/R41.md:47` ("omitted" items are implemented — `C_objectives.md:12,155,215`,
  `objective_progress.py:343,458-471,865-871,904`); R41 must state the PAX divergences for dp (`R41.md:108`),
  sar ties (`:96`), dyp "need not win" (`:90`).
- "Home system": existing per-player helper (`board_graph.home_positions_by_player`); T-0113 extends it later.
- Combo (plan ch. 11): Dictate Policy with Absol laws — Absol agendas are not coded yet; add a test with a plain
  PAX law card and note the Absol combo as open in `## Result`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official rule / ruling of the official card,
  record in `## Decisions for review`. Orchestrator readings (record them):
  - dp: literal PAX text — only a **For** outcome of a law counts.
  - uf: literal PAX text — presence at combat end; the official "flagship destroyed in that combat" disqualifier
    is dropped.
  - dyp: temporary ships (Z-Grav Eidolon, The Alastor) count as non-fighter ships (official ruling inherited).
  - btv / dyp "against a player": a neutral player is not a player (official handling).
  - ans: a technology's colour is its own colour; unit upgrades have no colour and match no planet.
- Kit: `tests/pax_kit.py`; guards `tests/test_pax_gate_objectives.py`, `tests/test_pax_literal_guard.py`.
- Bot value (§67.8 point 7) comes through `logic_for` for status secrets; event secrets need the bot offer path —
  check `src/engine/` uses the same offers.

## Steps

1. `src/core/objective_progress.py` — PAX declarations for the 13 status-phase secrets.
2. `src/core/objective_events.py` (+ `agenda_phase.py` call sites only if the outcome must be passed) — the 5 event
   secrets (btv, dyp, sar, uf, dp) with per-variant values.
3. `tests/test_pax_objectives_secret.py` (new) — one `PaxCardCase` per card + met / almost / not met.
4. Guard tables updated; `docs/rules/R41.md` fixes.

## Done when

- All 18 `coded` after `uv run python -m src.audit.pax_coverage --write`; every card has a `PaxCardCase`.
- `tests/test_objective_events.py`, `tests/test_objective_rulings.py`, `tests/test_objective_progress.py` unchanged
  and green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_objectives_secret.py tests/test_objective_events.py tests/test_objective_progress.py tests/test_objective_rulings.py tests/test_pax_gate_objectives.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes: same rules as T-0108 (`## QA` there): another lane may be running; commit only this ticket's files,
not `docs/PAX_COVERAGE.md`; never push.

## Out of scope

- Public objectives (T-0108), Absol agendas, frontend.

## Decisions for review

- **eh / hrm follow the rulings report's helper** (`View.in_non_home`: planets outside ANY player's home system) even
  though the PAX text says "outside of your home system". This is stricter than the "your home" reading used by the
  public T-0108 objectives; recorded here because the ticket named the helper explicitly.
- **ans planet colours** come from the OWNED FACTION technologies themselves (`TechnologyDef.types`), not from
  `View.color_counts()` (which is the whole technology pool). The card says "matching the prerequisite color of any of
  THOSE technologies". A copied Valefar technology keeps the copied card's faction/colour, which is how it "counts
  while copying" (the assimilator itself stays excluded, like `_p_faction_techs`).
- **gamf / mtm** use "other than YOUR home system" (only the scoring player's home is excluded), per the PAX text and
  R41's rule for "your home system"; the rulings-report shorthand "non-home" is read that way.
- **dp** (orchestrator reading): only a literal `"for"` outcome of a law counts, and only after it resolves; the
  agenda-start offer is not made in PAX. Official behaviour is unchanged (law stays / agenda start).
- **uf** (orchestrator reading): presence at combat end (space combat, flagship + 3 fighters, opponent is a player);
  the official "flagship destroyed in that combat" disqualifier is dropped.
- **dyp** (orchestrator reading): temporary ships (Z-Grav Eidolon, The Alastor) count as non-fighter ships (official
  ruling inherited); the win requirement and 5-ship number are the PAX text.
- **btv / dyp "against a player"**: a neutral player is not a player (official handling).
- **Bot value** (R67 §67.8 point 7): status secrets go through `logic_for` like the public ones; event secrets use
  `objective_events.claimable`, which `src/engine/legal.py` already enumerates and `src/engine/actions.py` claims
  through. No engine change was needed.
- **Dictate Policy + Absol laws** combo: Absol agendas are not coded yet (T-0122+). The dp rules test uses a plain
  PAX law; the Absol combo stays open.

## Result

**Changed**

- `src/core/objective_progress.py` — `_PAX_SECRET_OBJECTIVES` (all 18) + 13 status evaluators and shared helpers
  (`_pax_adapt_new_strategies`, `_pax_both_wormholes`, non-home influence/resources, `_pax_foster_cohesion`,
  `_pax_space_docks`, `_pax_dreadnought_systems`, `_pax_anomaly_systems` matching, `_pax_master_laws`,
  `_pax_mech_systems`, `_pax_legendary_non_home`, `_pax_note_owners`, `_pax_threaten_enemies`).
- `src/core/objective_events.py` — per-variant `_DYP_SHIPS` / `_DICTATE_LAWS`; PAX versions of btv, dyp, sar, uf
  (space/player/win/ground/fighters/different-wormhole-system clauses) and `on_laws_changed(..., for_outcome=...)` for dp.
- `src/core/agenda_phase.py` — passes `for_outcome=(outcome == "for")` when a law resolves.
- `tests/test_pax_objectives_secret.py` — new; 18 `PaxCardCase`s + met / almost / not-met boards + event offer tests.
- `tests/test_pax_gate_objectives.py`, `tests/test_pax_coverage.py`, `tests/test_pax_kit.py`,
  `tests/test_pax_catalogue_guard.py` — guard tables updated (coded status; inert cases now simulate a removed declaration;
  `objective_events.py` listed as a gate caller).
- `docs/rules/R41.md` — PAX divergences for btv, dyp, sar, uf, dp + the 18-secret-objective note.
- `docs/tickets/T-0109-pax-secret-objectives.md` — this ticket (`## Decisions for review`).

**QA**

- `uv run pytest -q tests/test_pax_objectives_secret.py tests/test_objective_events.py tests/test_objective_progress.py tests/test_objective_rulings.py tests/test_pax_gate_objectives.py tests/test_pax_coverage.py tests/test_pax_kit.py` — 246 passed.
- `uv run pytest -q tests/test_pax_catalogue_guard.py` — 1159 passed, 1 failed: `technologies:gls` (`partial` vs `coded`), T-0110 lane, not this ticket.
- Full: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — 8021 passed, 3 failed, 112 skipped. Failures are foreign: `technologies:gls` (T-0110), `test_settle_label_classification` (another session), and `test_pax_literal_guard` counts for `src/core/hooks/technologies_pax.py` / `src/core/production.py` (T-0110 lane). My own literal-guard entries were verified against the scanner.
- `uv run ruff check src tests` — no issues.
- `uv run mypy src tests` — no issues.
- `uv run python -m src.audit.pax_coverage --write` — all 18 `bsp_*` secret objectives report `coded`.
- Skipped: `tests/engine/` (ignored per ticket). No other skipped checks.

**Uncommitted (another lane's hunks, listed per ticket)**

- `tests/test_pax_literal_guard.py` — T-0110 hunks (`technologies_pax.py`, `production.py`) plus my counts; left uncommitted.
- `tests/pax_kit.py`, `src/core/variants.py`, `src/audit/pax_coverage.py`, `src/core/rules_hooks.py`, `src/core/production.py`,
  `src/core/hooks/technologies_pax.py`, frontend/production files — T-0110/other lanes, untouched.
- `docs/PAX_COVERAGE.md` — regenerated by the audit but not committed (T-0110 lane also edits it).

**Open**

- Dictate Policy + Absol laws: Absol agendas are not coded yet (T-0122+); the dp test uses a plain PAX law.
- The `eh`/`hrm` "your home" reading and the `gamf`/`mtm` home scope are recorded in `## Decisions for review`.

