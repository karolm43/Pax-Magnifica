# T-0114 review-fix round — handoff for a fresh builder (2026-12-06)

The DeepSeek builder `ses_db71dc0b1ffe9nj4ZVXiiEIvJf` stopped mid-round on the quota limit. This file is
its last compaction summary plus the user's decisions made in the morning. The working tree holds its
half-done hunks: **read `git diff` on the files below first**. The ~48 messages written after this summary
may have finished more items than "Completed" lists, so the tree is the truth.

## Objective
Fix the 13 reviewer findings on commit `5a3d1445` (T-0114, 14 PAX faction technologies). Make one new
self-contained commit with only your own hunks, add `### Review fixes` to the ticket's `## Result`, and
report the files, the QA output and the commit hash.

## User decisions 2026-12-06 (new, apply them)
- **Lazax Gate Folding PAX (Winnu, `lgf`)**: the extra infantry is placed when the Custodians token is
  **still on Mecatol Rex OR another player holds it**, i.e. whenever the Winnu player does NOT hold it
  (they have not taken it). Replace the old reading ("token no longer on Mecatol"). Update the ticket's
  `## Decisions for review` and `docs/rules/R62.md` §62.31.
- **Dimensional Splicer PAX (Creuss/Ghost, `ds`)**: the PAX text is "Assign these hits to your opponent's
  ships in that system." **The Creuss player assigns** the hits to the opponent's ships, as on the official
  card. This replaces the "untyped, opponent assigns" reading. SUSTAIN DAMAGE stays the hit unit owner's
  choice, as in the official card's flow (reuse the official assignment path, do not copy it). Update the
  ticket decision and R62.
- **L4 Disruptors** is a **Letnev** technology (not Hacan); the "one spend of 2+ TG" reading is accepted.

## Requirements
- A new commit with only your own hunks, staged through a filtered patch, self-contained; never push.
- QA: the ticket's batch command + `tests/test_pax_literal_guard.py` + `tests/factions/test_flow_coverage.py`
  + `tests/test_transaction*.py` + `tests/test_activity.py`; then the full non-engine suite
  (`uv run pytest -q -n auto --ignore=tests/engine`), `uv run ruff check src tests` and `uv run mypy src tests`
  once at the end.
- **T-0125 hunks are in the same tree and are NOT yours:** `src/core/law_tokens.py`,
  `src/core/hooks/agendas_pax_3.py`, `agenda_phase.py`, `agenda_tally.py`, `game_state.py`, the agenda
  parts of `rules_hooks.py`, `api/routers/agenda.py`, `api/bot_http.py`, `api/schemas/setup.py`,
  `engine/legal.py`, `engine/actions.py`, `agendas_laws.py`, `plots.py`, `secret_objectives.py`,
  `strategy_phase.py`, and the law parts of `card_amounts.py`. Never stage them. Also leave
  `docs/PAX_COVERAGE.md`, `docs/tickets/QUEUE.md`, `tmp_*`, `paxdump*`, `own.patch` alone.

## Decisions already taken by the builder
- The two relic hook points already committed in HEAD (`POINT_CAPACITY_SYSTEM_BONUS`,
  `POINT_TACTICAL_ACTIVATE_OWN_TOKEN_NORMAL`) stay. Say so in `## Result` and add no more.
- L4 gift: `economy.spend_trade_goods` gained `spent: bool = True`; `give_to_player` passes `spent=False`
  (a gift is not a spend). This keeps the Pillage guard (`taken=True`) intact.
- Card numbers go through `card_amounts.technology_amount(registry, tech_id, field)`, with a `(tech, field)`
  regex table (l4 spent/gain, pm gain/other, ic ships).
- HTP PAX has no exhaust: a PAX-specific ability function (no `exhaust_technology`, no refusal when
  exhausted), badge `exhausts=False`; update R62 and the test case.

## Work state at the summary
Completed:
- Item 1 partly: `spend_trade_goods(spent=...)`; the hook condition is `amount > 0 and not taken and spent`.
- Item 9: `movement.route_cargo` computes `ignore_cc` per route position (passes `position` to
  `_ignores_own_command_token`).
- Item 13 partly: `card_amounts.technology_amount`; L4 uses `card_amounts` + `ability_notes.note`;
  Production Biomes PAX uses `card_amounts` for 3/2.

Still open (check the tree):
1. Source edits: winnu HTP PAX (no exhaust, `TechContexts(..., exhausts=False)` in `technologies_pax.py`)
   **plus the new lgf decision**. arborec bio: `board_graph.neighbors_for_player` in `_bio_pax_routes`,
   `unit_ops.transfer_units`, mechs included. l1z1x `inheritance_inputs` / `_inheritance_ready`: owners =
   current foreign-structure owners ∪ `ctx["previous"]`. muaat `_mr`: per-tactical-action mark
   (`Duration.TACTICAL_ACTION` / `TURN` instead of `actions_this_turn`) + `ability_notes`. yin IC:
   `card_amounts` for the 3-ship limit. **ghost/creuss ds: the new assignment decision.**
2. `tests/test_pax_tech_faction.py`: HTP does not exhaust; `mechanisms=` on the 12 offer/ACTION cases; L4 gift
   test; Scepter of Emelpar + Magmus combo; Winnu Imperator vs `*_sftt` combo; Magmus per-action test;
   lgf (token on Mecatol / held by another player / held by Winnu) and ds (the Creuss player assigns) tests.
3. PAX API flows in `tests/factions/test_flows_{arborec,hacan,xxcha,jolnar,yin,ghost,sardakk,winnu}.py`
   (bio, pm, it, scc, ic, yso, ds, vpw, htp).
4. `docs/rules/R62.md` §62.31: HTP no exhaust; bio "ground forces incl. mechs"; l4 gift wording; lgf; ds.
5. QA, then stage own hunks only (filtered patch for shared files), commit with
   `git commit -- <paths>` or the filtered index, and add `### Review fixes` to the ticket in the same commit.

## Important context
- Commits so far: `5a3d1445` (T-0114 block), `45f2e7bf` (gate-test fix). A plain `git add <file>; git commit`
  once swept 10 foreign files. Always use a filtered patch / `git commit -- <paths>` and check
  `git diff --cached`.
- Baseline of the full non-engine suite after `45f2e7bf`: 1 failure (settle-label), since fixed by T-0127.
- `unit_ops.transfer_units(state, src, src_zone, dest, dest_zone, player_id, base_type, count)` is the
  central move.
- `MECATOL_PLANETS = ('mr','mrte')`; supernova system ids 43/80/81; wormhole system "82b" has 3 wormholes.
- F_muaat: Scepter of Emelpar gives no Magmus trade good (the Scepter path returns before
  `STRATEGY_TOKEN_SPENT`).
- Clean-checkout guard check: `git write-tree` + `git commit-tree` + `git worktree add --detach`, then run the
  guards there.
