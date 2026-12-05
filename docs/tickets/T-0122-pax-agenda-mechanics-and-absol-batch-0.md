---
id: T-0122
title: Absol agenda mechanics (top voter, exhaust a strategy card, notes in vote order) plus 10 Absol agendas
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the agenda phase knows who cast the most votes for an outcome, can exhaust a strategy card by its
initiative and hands promissory notes over in vote order, and these 10 Absol agendas resolve by their Absol text,
while an official game is unchanged: Archived Secret, Armed Forces Standardization, Compensated Disarmament, Swords
to Plowshares, Economic Equality, Colonial Redistribution, Research Grant Allocation, Seed of an Empire, Public
Execution, Incentive Program.

## Context

- Deck: `assets/data/agendas/absol.json`; 50 namesakes keep the official id (`assets/config/pax.json:337-388`),
  10 keep `absol_*`; `inherit_official` empty (`pax.json:390`) ⇒ replaced cards are inert
  (`src/core/rules_hooks.py:890-908`, `tests/test_pax_gate_notes_relics_agendas.py:246`). All official templates have
  hooks in `src/core/hooks/agendas_*.py`; each PAX card = a `variant=` registration under the **same** id.
- **Shared mechanics (build once in `src/core/agenda_phase.py` or a new `agenda_tally.py`, each with its own tests):**
  - M1 top voter for an outcome: no helper today (`agenda_phase.voters_for` ~774 lists voters, `totals` ~495 per
    outcome). Orchestrator reading (gap policy): the player who cast the most votes for that outcome; a tie → the
    speaker decides (`docs/rules/R67.md:177`); nobody voted for it (speaker tie-break) ⇒ no top voter
    (`R_agenda_phase.md:41`); "the other top voter" when the elected player is the top voter ⇒ the next one, or none.
  - M2 exhaust a strategy card by initiative: `exhaust.exhaust_strategy_card` (`exhaust.py:69`) needs the owner — add
    the initiative → owner lookup.
  - M5 give notes in vote order: orchestrate over `promissory_notes.transfer` (~21), `can_receive` (~71),
    `giveable` (~90); the giving player picks the note (offer for the player and the bot).
- Cards (official id → Absol core): secret (elected draws 2 secrets, pays 1 note to the other top voter);
  standardization (3/3/2 tokens, other top voter gives a note); disarmament (ground forces removed, 1 TG per
  infantry, **2 per mech** — the official `C_agendas.md:72` / `agendas_directives.py:462` branch must not be
  inherited); plowshares (half infantry down, TG each, top "For" voter explores those planets);
  economic_equality (TG to supply, commodity 3, top "For" replenishes; Against doubles TG); redistribution (units
  home, fewest-VP player may place 3 infantry); grant_reallocation (elected researches; the other top voter pays 2 TG
  per prerequisite); seed_empire (most / least VP with speaker ties, notes in vote order); execution (exhaust planets,
  reveal action cards, top voters take them, speaker → top "For" voter — official `agendas_directives.py:504` not
  inherited); incentive (reveal a stage I/II objective; top voter scores it or draws 2/3 action cards).
- Rules `docs/rules/R67.md` §67.8 and D-definitions (~120-180), `R51.md` (agendas). Rulings `C_agendas.md`,
  `R_agenda_card.md`, `R_agenda_phase.md`. Doc fixes here: `R67.md:50-52` count of Absol-only entries (deck has
  10 ids), `R51.md:36` "Absol — later" stale, `R51.md:39` `agenda:<id>` vs `agendas_common.py:56` `agendas:<id>`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review` (the M1 reading above included). A card with no reasonable analogue stays `text-only`.
- Every choice pops up in the agenda window (`AgendaOverlay` already exists on the frontend — backend offers only);
  Activity entries; bot uses the same offers. Kit `tests/pax_kit.py`.

## Steps

1. M1 / M2 / M5 with tests (`tests/test_agenda_tally.py` or inside the batch file).
2. `src/core/hooks/agendas_*.py` — `variant=` registrations for the 10 cards.
3. `tests/test_pax_agendas_0.py` (new) — one `PaxCardCase` per card, each outcome tested.
4. Doc fixes above.

## Done when

- The 10 cards `coded`; the three mechanics have their own tests; official agenda tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_agendas_0.py tests/test_agenda_phase.py tests/test_pax_gate_notes_relics_agendas.py tests/test_pax_literal_guard.py
```

(Add the official agenda test files you touch; name them in `## Result`.)

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117. Never push.

## Out of scope

- Other Absol agendas (T-0123..T-0126), Covert Legislation (stays inert), frontend.

## Decisions for review

1. **M1 top voter (implementation of the orchestrator's reading).** `core.agenda_tally.top_voter` is
   the player with the most votes for an outcome. A tie is decided by the **speaker** when the
   speaker confirms the outcome (`agenda_phase.confirm_outcome` -> `ask_top_voter`), i.e. after the
   count-reaction window (vote-changing cards like PAX Bribery / Hack Election resolve first); the
   speaker's order is stored in `AgendaPhaseState.top_voter_order`. The question is asked only for
   the cards that declare the read (`agenda_tally.declare_top_voter(..., variant=absol)`), so an
   official game is never asked. Nobody voting for an outcome = no top voter (R_agenda_phase 41). A
   card that forgets to declare falls back to voting order - development guard only; the nine cards
   that read the count all declare it.
2. **"The other top voter"** = the most-votes voter for the outcome **excluding the elected player**;
   for an elected planet, excluding **the planet's owner** (the text says "other player" and the
   card rewards the owner). If nobody is left, no note is given.
3. **Seed of an Empire has no "most votes" clause.** Its note order is "most to least votes"; equal
   counts keep the voting order (R67 67.7 settles only "the player with the most votes", not the
   giving order). No TopVoterQuery and no speaker question for this card.
4. **Research Grant Allocation.** The elected player **gains** the non-faction technology for free
   (the Absol text has no payment clause; the official fleet-token clause is not inherited). The other
   top voter pays **2 TG per prerequisite** to gain the same technology; the offer is skipped when they
   already own it or cannot afford it.
5. **Incentive Program.** The top voter scores the revealed objective when it is scoreable under the
   normal requirements and automatic payment (status phase ignored, `ignore_phase=True`); otherwise
   they draw 2 (For) / 3 (Against) action cards. The "may" is read as "scores when able", with no
   separate decline (the alternative branch only exists for "if they do not meet the requirements").
6. **Swords to Plowshares is `partial` (declared).** Everything except "explore **every** planet from
   which their infantry were removed" is coded: the For effect removes half the infantry **rounding
   down** (official rounds up) and pays 1 TG each; Against places 1 infantry per controlled planet for
   the top "Against" voter. The exploration window is opened **automatically** for the top "For"
   voter in the **first** system that has explorable removed planets; planets in other systems are
   not queued (the engine opens one exploration position at a time). No follower-ticket analogue.
7. **Economic Equality.** "All players have a commodity value of 3" is a **set value**
   (`economy.commodity_value_set`, FORBID hook): it replaces the faction base **and** ignores other
   modifiers while the law is For. Returning TG is a forced card return through the official
   `_return_trade_goods` (now Pillage-safe: `taken=True`, F_mentak pillage 11 covers voluntary
   spending). Against doubles the top voter's TG and every other player loses `floor(gained / 3)` TG.
8. **Compensated Disarmament.** Mechs are worth 2 TG, infantry 1 TG; a structure that is also a ground
   force (Hel-Titans) is removed but pays nothing (the text counts infantry and mechs only). The
   "other top voter" is read before the units leave because control may settle away from the owner.
9. **Armed Forces Standardization** keeps the official token-setting function unchanged (including the
   Mahact foreign-fleet-token clarification) and adds only the Absol note clause.
10. **Colonial Redistribution.** All removed units, whatever their owner, are placed by the controller
    on **one** chosen planet they control in their home system (the text allows "1 or more"; one is a
    legal answer) - no capacity check for ground forces. The "other player with the fewest VP" excludes
    the controller; the chosen player's 3-infantry placement is an optional offer, shown only when
    infantry can really be placed (reinforcements / no DMZ).
11. **Public Execution.** The elected player is **not** blocked from voting (that clause belongs to
    the official text and is not inherited). Takers are the voters for the elected player except the
    elected player, one at a time in vote order; a taker may take nothing. The hand is revealed
    through `GameState.action_card_reveal`; the rest is discarded after the last taker.
12. **Confusing Legal Text (T-0115) stays `partial`.** The M1 helper gives the plain top voter, but
    the card needs a proponent/dissenter **status override** (its player becomes/ displaces the top
    voter, "if able", and the previous one is "after you") before the outcome effects read the count -
    that is a separate consumer from the lookup, not built here. The card's elected-player clause
    still works; reason recorded in `rules_hooks` (unchanged) and here.

## Result

### Changed files
- New: `src/core/agenda_tally.py` (M1 top voter + speaker tie decision, M5 notes in vote order,
  vote-order ranking), `src/core/hooks/agendas_pax.py` (the ten Absol cards, variant `absol`),
  `tests/test_agenda_tally.py`, `tests/test_pax_agendas_0.py`.
- `src/core/agenda_phase.py` (speaker tie question in `_conclude`, `confirm_outcome` gate, clear on a
  new agenda), `src/core/game_state.py` (`AgendaPhaseState.top_voter_order`), `src/core/exhaust.py`
  (M2: `strategy_card_owner` / `exhaust_strategy_card_by_initiative`),
  `src/core/hooks/agendas_common.py` (`variant=` on `on_outcome`; the two PAX tally hooks),
  `src/core/hooks/__init__.py` (module registration).
- Docs: `docs/rules/R51.md` (51.7: the ten cards + mechanics; stale "Absol later" and
  `agenda:<id>` -> `agendas:<id>` fixed), `docs/rules/R67.md` (67.2: 7 names = 10 deck entries).
- Guards: `tests/test_pax_literal_guard.py` (classification for the new module),
  `tests/test_pax_catalogue_guard.py` (`agenda_tally.declarations` enumerated),
  `tests/test_central_points.py` (`agendas_pax.py` may adopt the state returned by the pure
  `objectives.score_public`, like `strategy_cards/imperial.py`).

### QA (run in this session)
- Batch: `uv run pytest -q tests/test_pax_agendas_0.py tests/test_agenda_tally.py
  tests/test_agenda_phase.py tests/test_pax_gate_notes_relics_agendas.py
  tests/test_pax_literal_guard.py` - **70 passed** (18 new + the official agenda/guards).
- Official agenda files touched/covered: `tests/test_agenda_effects.py`,
  `tests/test_agendas_smoke.py`, `tests/test_agenda_deck_variants.py`,
  `tests/test_reactions_agenda.py` - **149 passed**.
- `tests/test_pax_kit.py`, `tests/test_official_cards_engine.py`, `tests/test_central_points.py`,
  `tests/test_activity.py`, `tests/test_actor_guard.py`, `tests/test_pax_catalogue_guard.py` - green.
- Full: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` - **8132 passed,
  112 skipped, 1 failed**: `test_settle_label_classification` (`reaction_settings.py` label, another
  lane's change; explicitly out of scope).
- `uv run ruff check src tests` - green. `uv run mypy src tests` - green (761 files).
- `uv run python -m src.audit.pax_coverage --write` - 9 cards `coded`, Swords to Plowshares `partial`
  (as declared); `docs/PAX_COVERAGE.md` regenerated but **not committed** (orchestrator owns it).
- `uv run python -m src.audit.timing_catalog --write` not needed: no new `GameEvent`.

### Commit / lane notes
- Committed locally with only this ticket's files (the orchestrator reviews the hash).
- Files with another lane's uncommitted hunks stayed uncommitted: `docs/rules/R67.md` (my 67.2
  count fix is in the same file as T-0113's 67.9), `tests/test_pax_literal_guard.py` (my
  `agendas_pax.py` classification block is in the same file as T-0113's hunks),
  `docs/PAX_COVERAGE.md` (generated, orchestrator owns it).
- Nothing pushed.

### Open questions
- Swords to Plowshares: is opening one exploration window per system (instead of queueing all) the
  accepted simplification, or should the exploration state learn a multi-position queue (T-0120)?
- Confusing Legal Text: the proponent/dissenter override needs its own ticket (T-0115 follow-up).

### Review fixes
- **Seed of an Empire** has no "most votes" clause: its `TopVoterQuery` was removed (notes in vote
  order, no speaker question; Decision 3).
- **Colonial Redistribution**: the 3-infantry offer is gated by **infantry** reinforcements
  (`production.reinforcements_left`; `None` = replacement tokens) instead of command tokens, and is
  not offered when nothing can be placed.
- **Economic Equality**: "commodity value of 3" is now a **set value** (`POINT_COMMODITY_VALUE_SET`
  FORBID point read by `economy.commodity_value`), so other modifiers do not change it; the TG return
  uses the official `_return_trade_goods`, now Pillage-safe (`taken=True`).
- **Outcome tests added**: Swords to Plowshares Against, Seed of an Empire Against, Incentive Program
  score branch, Compensated Disarmament structure-GF pays nothing, Public Execution speaker-token
  branch, a tie through the real `_conclude`/`confirm_outcome` path, a vote-changing card before the
  question, and an official-registry tie asking nothing.
- **Activity**: the speaker's tie decision and each note handover leave an `ability_used` fact
  (`ability_notes` in the two hooks) and are asserted in `tests/test_activity.py`; no new fact type,
  so `describeActivity.tsx` is unchanged.
- **One exclusion helper**: `agenda_tally.other_top_voter_for` (with `elected_exclusion`) is used by
  all cards; the dead `other_top_voter` / `voters_by_votes` aliases are gone.
- **Keys**: the deferred-effect keys use `agendas_common.effect_key`; the hooks use `covers`.
- **Determinism**: the ground-force type tuple in Disarmament is no longer a set.
- **Tie timing** (orchestrator decision): the question is asked in `confirm_outcome`, after the
  count-reaction window; no question is asked at the count itself.
- **Interpretations** are marked with ⚠ in `docs/rules/R51.md` (Research Grant free/no-prerequisite
  clause; Incentive "may" = scores when able; commodity set; Seed order; redistribution gate).
- **`_adopt` removed**: Incentive Program uses `GameState.adopt`; the `tests/test_central_points.py`
  allowlist widening was reverted.

Review QA: batch command **79 passed**; `tests/test_agenda_tally.py` + `tests/test_activity.py` +
official agenda files **green**; the final full non-engine suite leaves only other lanes' failures
(T-0117 `test_flow_coverage` / `letnev.py` central-point write, and `test_settle_label_classification`);
`uv run ruff check src tests` and `uv run mypy src tests` are green on the whole tree.
