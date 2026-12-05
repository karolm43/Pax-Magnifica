---
id: T-0112
title: PAX capture mechanics plus the 7 PAX cards that capture
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game destroyed infantry and ships can be captured by the PAX cards that say so and come back onto the
board as the cards describe, and a planet gained with enough infantry comes in readied: Infantry II, Letani
Warrior II (Arborec), Spec Ops II (Sol), Crimson Legionnaire II (Mahact), Self-Assembly Routines, Salvage and the
plot card Seethe (Firmament). An official game is unchanged.

## Context

- Cards: unit upgrades bsp_inf2 (unit bsp_infantry2), bsp_lw2 (bsp_arborec_infantry2), bsp_so2
  (bsp_sol_infantry2), bsp_cl2 (bsp_mahact_infantry2); tech bsp_sar; action card bsp_salvage; plot bsp_seethe.
  Text: `assets/data/units/black_spectrum.json` (~3-73), `technologies/black_spectrum.json` (~49-59),
  `action_cards/black_spectrum.json` (~120-127), the PAX plots file (~3-8).
- Rules `docs/rules/R67.md` §67.8 and ~168 (captured own infantry: not limited by reinforcements), `R61.md`
  (capture), `R62.md:495` (Seethe). Rulings: `docs/rules_tirules/R_capture.md` (authority), `C_units.md`,
  `C_technology.md`, `C_action_cards.md`, `F_arborec.md`, `F_sol.md`, `F_mahact.md`, `F_firmament.md`.
- Existing capture code (rulings report 2026-12-05): own-unit capture supported (`core/capture.py:45-47,116-131,
  267-281`, state `game_state.py:812-816`); fighter/infantry → ownerless token (`capture.py:24-36,122-125,250-257`);
  capture-on-destruction hook (`capture.py:176-194`, `rules_hooks.py:417`, precedent Reanimator `cabal.py:199-210`);
  blockade return (`capture.py:98-113,312-354`); spend captured as cost (`production.py:637,813-870`).
  **Missing (build once, in `core/capture.py`):** (a) place a captured unit/token back onto the board (a core
  function + the offer; today only the decrement exists); (b) "return 1 captured unit and produce a unit of the
  same type in this combat" (Self-Assembly); (c) "gain that planet readied if you have more infantry than its
  resource value" — precedent Bastion Liberate `bastion.py:208-230`, planet gain is exhausted in
  `control.py:45-54,124-125`, `invasion.py:729-732`. Each new mechanic gets its own tests; cards only use them.
- Infantry II roll/place code to reuse: `technologies_passive.py:177-206` (roll), `:256-271` (place), `:295-315`
  (windows). Spec Ops II threshold 5-10: today's parse (`technologies_passive.py:40,48`) falls back to 6 — read the
  number from the PAX card text. Mahact commodity clause `mahact.py:469-478`. Seethe official
  `firmament.py:441-575`, `plots.py:126`, `capture.from_board` (`capture.py:222-235`). Salvage window: start of
  Assign Hits, reaction plumbing `reactions_combat.py:1389-1419`, `combat.destroyed_ships` (`game_state.py:960`).
- Stale R text to fix: `docs/rules/R61.md:45` misquotes R_capture as "non-structure" (`R_capture.md:10,15` say
  "non-fighter ship or mech"); keep the code behaviour if a ruling supports it, otherwise align with R_capture and
  record the change. `R61.md:45` priority "first that allows captures it" has no ruling — record.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official rule / ruling, record each choice in
  `## Decisions for review`. Orchestrator readings (record them):
  - Several effects may capture the same destroyed unit: keep the existing order in `capture.py:187-194`.
  - Captured own infantry of PAX Infantry II goes to the capture pool (`captured_tokens`, Reanimator model), not to
    the official `infantry_ii_on_card` counter.
  - "Readied": strictly more infantry (only infantry; Sol: more than resource **or** influence) on that planet
    right after gaining it.
  - Seethe "each unit": units that cannot be captured by `R_capture.md` follow what R_capture says for them; if it
    says nothing, they stay (not destroyed). Third-party units on that planet follow the official Seethe
    assumption at `R62.md:495`.
  - Self-Assembly: production limits apply (reinforcement cap); ships go to the space area, ground forces to the
    planet of that combat.
  - Salvage: fighters count as ships (captured as tokens per `R_capture.md:15`); "destroyed during this step" =
    `combat.destroyed_ships` of that Assign Hits step.
  - Seethe status-phase return with empty reinforcements: `R_capture.md:30` (notes/6) applies.
  A card with no reasonable analogue: leave it `text-only`, explain in `## Result`, finish the rest.
- Every visible effect → Activity (`core/activity.py`, `tests/test_activity.py`); every player choice pops up as an
  offer and is reachable by the bot; API scenario where a flow exists (`tests/factions/test_flows_<faction>.py`
  for Arborec/Sol/Mahact/Firmament, guard `test_flow_coverage.py`). Kit `tests/pax_kit.py`.

## Steps

1. `src/core/capture.py` (+ `control.py` / `invasion.py` hook points) — the three missing mechanics with tests.
2. `src/core/hooks/technologies_passive.py`, `hooks/factions/mahact.py`, `firmament.py`, action-card reactions —
   PAX registrations for the 7 cards.
3. `tests/test_pax_capture.py` (new) — mechanic tests + one `PaxCardCase` per card; flow scenarios.
4. `docs/rules/R61.md` / `R67.md` fixes.

## Done when

- The 7 cards `coded`; the three mechanics have their own tests; official capture / Cabal / Infantry II tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_capture.py tests/test_capture.py tests/factions/test_cabal.py tests/factions/test_mahact.py tests/factions/test_firmament.py tests/test_pax_literal_guard.py
```

(Skip any file that does not exist; name the replacement in `## Result`.)

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0110: commit only this ticket's files, not `docs/PAX_COVERAGE.md`; never push.

## Out of scope

- Space docks and ship upgrades (T-0113), other techs, objectives, frontend.

## Decisions for review

Orchestrator readings applied as given (2026-12-05): one-capture order kept; PAX Infantry II revive goes to
`captured_tokens`; "readied" = strictly more infantry (Sol: more than resource OR influence); third-party units
on a Seethe planet follow the official assumption (R62:495); Self-Assembly keeps production limits; Salvage
counts fighters as ships; Seethe's empty reinforcements use R_capture notes/6. Where the text was silent I took
the closest ruling (below).

- **"May capture" clauses are automatic** (Seethe's once-per-combat capture, Self-Assembly's exhaust clause):
  `capture.on_destroyed` is a PERMIT chain with no decline offer, and a decline would only be useful if the
  capture were harmful. Self-Assembly pays the exhaust exactly when its own hook captured the unit
  (`captured_with` in the `UNIT_DESTROYED` context, added to the central point). If the user wants a real
  "decline" offer inside a destruction, it needs a new pausing point in the capture chain.
- **Crimson Legionnaire II commodity**: the official per-unit decision is reused (`CL_PICK`); with no real
  choice (0 commodities) it is applied automatically, as the official card already did.
- **Self-Assembly's reproduce**: accepts a captured unit of any owner (the card says "1 captured unit"); its own
  captured unit always works (returning it refills the pool). A type that cannot stand in the combat's zone (a
  ground force in space combat) is not offered. Production limits through `board_reinforcements` (notes/6 too;
  the player picks a board source, but Self-Assembly's own units never need one).
- **Salvage window**: "at the start of the Assign Hits step" = the first `HITS_ASSIGNED/BEFORE` pause of that
  step (the engine's only pause inside the step; the effect is scoped to that round + the assigning player).
- **Seethe status form**: one `pairs` field ("captured unit → destination zone") plus a "take from the board"
  field that appears only when a type has no reinforcements. Ships go to space, ground forces to a planet the
  Obsidian controls in a qualifying system (a system with the Obsidian's units and no other player's units).
- **Infantry II family placement**: destinations are parsed from the card text (home system, a planet with a
  structure, a war sun, a flagship); "home system" goes through `board_graph.is_home_for_player` (T-0113), so a
  PAX dock planet counts while its owner is the active player. If no destination exists the pieces stay
  captured (no silent return to reinforcements - the PAX text has more destinations than the official one).
- **R61:45 fix**: R_capture lists only non-fighter ships/mechs (sheet) and fighters/infantry (tokens); structures
  are neither and are never captured. The old "non-structure" quote was wrong; behaviour unchanged.

## Result

Status: review. The three mechanics live in `src/core/capture.py` and are tested directly; the seven cards are
`coded` in `docs/PAX_COVERAGE.md`; the official game is unchanged (each card has an official half in the kit).

Changed files:
- `src/core/capture.py` - `place_captured`, `produce_from_captured`, `can_produce_from_captured`,
  `ready_gained_planet`; `on_destroyed` returns the capturing effect (for Self-Assembly's cost).
- `src/core/unit_ops.py` - passes `captured_by` / `captured_with` into `UNIT_DESTROYED`.
- `src/core/hooks/technologies_passive.py` - PAX infantry family (threshold from "N-10", capture roll, parsed
  destinations, placed captured infantry, gained planet readied) and Self-Assembly Routines (capture + exhaust,
  return-and-produce once per combat), PAX tech-window contexts, data-driven unit entries.
- `src/core/hooks/factions/mahact.py` - PAX Crimson Legionnaire II (capture, commodity choice, placement,
  readied) reusing the family helpers.
- `src/core/hooks/firmament_pax.py` - PAX Seethe (capture on reveal, once-per-combat defender capture, status
  return + replacement with notes/6).
- `src/core/hooks/reactions_combat.py` - PAX Salvage (window, capture of the step's losses, trade goods).
- `tests/test_pax_capture.py` (new) - mechanics, one `PaxCardCase` per card, clause tests.
- `tests/test_pax_gate_plots.py` - Seethe is now PAX-coded (gate expectations updated).
- `tests/factions/test_flows_firmament.py` - PAX Seethe status through the API.
- `docs/rules/R61.md`, `docs/rules/R67.md` (§67.10) - rules entries; left uncommitted: both files also hold the
  leaders lane's hunks.
- `tests/test_pax_literal_guard.py` - my new replaced-id reads classified; left uncommitted (leaders lane hunks).
- `tests/factions/test_flows_mahact.py` - PAX Crimson Legionnaire API scenario (`@covers("technologies:cl2")`);
  left uncommitted (leaders lane hunks).
- `docs/PAX_COVERAGE.md` - regenerated by `pax_coverage --write`, NOT committed (orchestrator regenerates it).

QA (this session):
- batch: `uv run pytest -q tests/test_pax_capture.py tests/test_capture.py tests/factions/test_cabal.py
  tests/factions/test_mahact.py tests/factions/test_firmament.py tests/test_pax_literal_guard.py` -> 198 passed.
- final: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` -> 8204 passed, 112 skipped,
  1 failed: `test_settle_label_classification` (`reaction_settings.py:54`, another lane's uncommitted line -
  named as not ours).
- `uv run ruff check src tests` -> clean. `uv run mypy src tests` -> clean (763 files).
- `uv run python -m src.audit.pax_coverage --write` -> all seven cards `coded`.
- Also green: `tests/test_pax_catalogue_guard.py` (1220), `tests/test_pax_gate_plots.py` (20),
  `tests/test_pax_coverage.py`, `tests/test_pax_action_cards.py`, `tests/test_pax_unit_upgrades.py`,
  `tests/test_activity.py`, `tests/test_pax_kit.py`, `tests/factions/test_flow_coverage.py`.

Open questions:
- A real decline offer for the automatic "may capture" clauses (destruction chain has no pause today).
- Whether a ground force may be produced into a space combat by Self-Assembly when the capturer has a war sun
  there - the current reading offers only types that can stand in the combat's zone.

### Review fixes (commit after ea972acf)

1. **Refused capture pays nothing.** `capture.on_destroyed` returns `None` and skips the note when
   `capture_removed` takes 0 (blockade, R_capture 6), and continues to the next capturer. The Seethe
   once-per-combat marker moved out of the PERMIT into a `UNIT_DESTROYED/AFTER` hook conditioned on
   `captured_with`/`captured_by`, so a refused capture does not burn it. Tests: the central point with a
   blockaded dock, Seethe blocked then allowed in the same combat, Self-Assembly not offered when another
   effect captured the unit, Salvage pays no trade good when the blockade refuses.
2. **Self-contained tests committed.** `tests/factions/test_flows_mahact.py` (its leader hunks are T-0117,
   committed as 34f36a67) and `tests/test_pax_literal_guard.py` (T-0115/T-0117/T-0122, all committed) are
   committed whole with this fix. The literal guard's only remaining red is `agendas_pax_1.py` (untracked,
   T-0123 - another lane). The cl2 flow scenario is included.
3. **Self-Assembly reproduce with empty reinforcements:** the form now shows a per-type "take from the board"
   choice (R_capture notes/6, like Seethe) and the effect passes it; a type with no legal board source is not
   offered. Test moves a mech from the board to the combat planet.
4. **Salvage window:** only a player who is the attacker or defender of that combat gets the window
   (`_salvage_pax_condition`); a third player is tested to have no window.
5. **Seethe pairs are kind-pure:** two pair fields (ships → space zones, ground forces → planet zones, plus
   their board-source fields), so the form cannot express a ground force in space. The effect still validates
   every pair. Test inspects the generated targets.
6. **Self-Assembly's "may exhaust to capture" is an explicit offer** (`optional=True`, no inputs) to the
   owner/bot; declining leaves the unit destroyed and the card ready; accepting captures and exhausts. Seethe's
   free capture stays automatic (capturing is never harmful) - recorded.
7. **One zone predicate:** `capture.space_zone_fits` is used by `place_captured`, `produce_from_captured`,
   `firmament_pax` and `technologies_passive`.
8. **Per-source infantry pool:** the PAX Infantry II family and Crimson Legionnaire II keep their captured
   infantry on `PlayerState.infantry_ii_on_card` (the card's own pool), not in the shared `captured_tokens`
   ring; the card places only what it captured itself, and tokens captured by Reanimator/Salvage/Seethe are
   untouched. This supersedes the earlier "Reanimator model" reading. Test: the cl2 scenario now differs from
   the official card through the PAX placement (war sun) and the shared-pool isolation.
9. **Activity:** `tests/test_activity.py` now derives feed entries from the real PAX effects (Seethe reveal
   capture with `lost`/`victim`, Self-Assembly capture, gained planet readied with `planet`/position).

QA after fixes: batch command + `tests/test_activity.py` + `tests/factions/test_flow_coverage.py` +
`tests/test_pax_literal_guard.py` -> see the commit report; the literal guard's only failure is the other
lane's untracked `agendas_pax_1.py`. Full non-engine suite, `ruff` and `mypy` run once at the end.
