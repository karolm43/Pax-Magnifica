---
id: T-0309
title: Window-reach audit for every non-action-card component with a timing window
status: done
owner: builder
scope: backend
created: 2026-12-10
---

## Goal

Answer the user's question "are these all such windows?" for every component, not only action cards. T-0255 checked
all 142 action cards: can a human still play the card before another player's click closes its window? Nobody has
checked the other ~245 components that react in a timing window: promissory notes, leaders, faction abilities,
technologies, breakthroughs, relics, exploration cards. This ticket classifies each of them the same way
(waits / holder-gated / rewind / closed by a die roll / slips / unreachable) for the official and the PAX content set,
and writes a report. It only finds and records. User decision 2026-12-10.

## Context

- The action-card audit to mirror: `src/audit/action_card_windows.py`. Entry `main` `:849-861`, `analyse_all()`
  `:622-630` (official + PAX), `analyse` `:520-615`, which loops over `ComponentCategory.ACTION_CARD` (`:526`) and
  reads points from `reaction_cards.spec_for` (`:530`, `:552`). Generic parts that can be reused by import:
  `pause_coverage` (`:224-230`, reads `PAUSE_POINTS`), `irreversible_reasons` (`:233`, probes
  `hold_rewind.is_irreversible_step`), `providers()` (`:359-390`, AST over `@window_provider`), `RULES`/`PointRule`
  (`:98-187`, the closing step of each point), `_point_class` (`:429-483`), `render_markdown` (`:667`). Report shape:
  `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` (method, counts, one table per class).
- Where the other components register their windows:
  - promissory notes: `src/core/promissory_play.py:329` `reaction_points`, `:359` `faction_note_owners`, `:403`
    `_reaction_window`; providers `src/core/hooks/promissory_generic.py:223`, `src/core/hooks/promissory_pax.py:612`;
  - leaders / abilities / technologies: `src/core/faction_components.py:201` `window_use` (registries `_WINDOW_USES`
    `:65`, `_VARIANT_WINDOW_USES` `:66`), tech abilities via `register_ability`;
  - triggered offers (`rules_hooks` optional hooks -> `pending_offers`): an offer blocks the game until answered
    (`phase_flow.ready_to_auto_advance` `src/core/phase_flow.py:96-99`, `end_turn`), so an offer-channel use is
    `waits` by construction - prove it once in a test, do not re-derive per component;
  - visibility: `src/core/timing_view.py:150` `live_relations`, `:183` `live_points`.
- The universe and the channels already exist: `src/audit/timing_reach.py` `analyse` (`:145-187`, `Reach.channels`
  = auto / offer / hand / now / button / mod / rule, plus dead hooks / hand / effects) and `src/audit/timing_catalog.py`
  `collect` (`:159-221`; its `docs/OKNA_CZASOWE.md` §3 counts components that react in a window: abilities 51,
  breakthroughs 20, explores 2, leaders 73, promissory notes 28, relics 10, technologies 57; galactic events are
  excluded by the user, T-0260 `assets/excluded_components.json`). Do not read `docs/OKNA_CZASOWE.md` in full.
- Class meaning per channel (the builder confirms each against the engine, as T-0255 did):
  `auto` / `rule` / `mod` = no player decision, not in the report (count only); `offer` = waits;
  `hand` (promissory notes) = same classification as action cards (pause, hold, queue, gate);
  `now` / `button` (a use the player starts during a window, e.g. a leader or an exhaust ability) = classify by the
  window's closing step exactly like a hand card. Anything the rules table cannot classify is `unreachable`, never
  silently skipped.
- Do **not** edit `src/audit/action_card_windows.py` or `tests/test_action_card_windows.py` (owned by T-0301 and
  T-0307). Import what you need, private helpers included. If a helper must change to be reusable, stop and write
  `## Question`.
- Expected follow-up: T-0307 (agenda start / strategy-card return) and T-0310 (pause before combat and invasion
  rolls) add pause points; components at those points will move to `waits` when T-0310 re-runs this audit. The report
  of this ticket is the "before" picture.

## Steps

1. `+src/audit/component_windows.py` - `analyse(registry)` over every non-action-card, non-excluded component that
   `timing_reach` gives a player-decision channel (`offer`, `hand`, `now`, `button`); for each window point: the class,
   the closing step and its block kind (`roll` / `draw` / `phase`), the provider or registration `file:line`, the
   channel. `analyse_all()` for official + PAX, `render_markdown`, `main` with `--write` to
   `+docs/audit/2026-12-10/COMPONENT_WINDOWS.md`.
2. Report layout like `ACTION_CARD_WINDOWS.md`: method, counts per category x class (official / PAX), then one table
   per class, worst first: `slips`, `closed by a die roll`, `unreachable`, `rewind`, `holder-gated`, `waits`. A PAX row
   whose component is identical to the official one is labelled `official (also in PAX)`, as in
   `docs/audit/text_vs_code/SUMMARY.md`.
3. `+tests/test_component_windows.py` - static contract (every component classified exactly once per content set,
   every point has a closing rule, pause coverage read from `PAUSE_POINTS`, no excluded component listed) plus one
   API scenario per non-trivial class with `Flow` (copy the shape of `tests/test_action_card_windows.py:238-431`):
   one `waits` (an optional offer blocks the next step), one `rewind`, and one `slips` / `die roll` case if any exists.
4. Run `uv run python -m src.audit.component_windows --write`; in `## Result` list every `slips`, `die roll` and
   `unreachable` row (component, set, timing text, closing step) so the director can write fix tickets.

## Done when

- `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` exists with counts and per-class tables for official and PAX.
- Every non-action-card component with a player-decision channel appears exactly once per content set.
- `tests/test_component_windows.py` green; no change in `src/core/`, `src/api/`, `src/engine/`, `frontend/`.

## QA

```bash
uv run pytest -q tests/test_component_windows.py tests/test_timing_reach.py
uv run python -m src.audit.component_windows --write
uv run ruff check src/audit/component_windows.py tests/test_component_windows.py
uv run mypy src/audit/component_windows.py tests/test_component_windows.py
uv run python -m src.audit
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Fixing any window (pause points, gates): T-0307, T-0310 and later tickets from this report.
- Action cards (already in `ACTION_CARD_WINDOWS.md`) and galactic events (excluded by the user).
- Editing `src/audit/action_card_windows.py`, `tests/test_action_card_windows.py`, `src/audit/timing_reach.py`,
  `src/audit/timing_catalog.py`.
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).

## Result

### Changed files

- `+src/audit/component_windows.py` - the audit (`analyse`, `analyse_all`, `render_markdown`,
  `main --write`).
- `+tests/test_component_windows.py` - static contract + two API scenarios (`Flow`).
- `+docs/audit/2026-12-10/COMPONENT_WINDOWS.md` - generated report (counts, per-class tables).
- this ticket.

Only the four files above; nothing in `src/core/`, `src/api/`, `src/engine/`, `frontend/`,
`src/audit/action_card_windows.py` or `tests/test_action_card_windows.py` was edited.

### QA

`uv run pytest -q tests/test_component_windows.py tests/test_timing_reach.py`

```text
28 passed in 144.82s
```

`uv run python -m src.audit.component_windows --write`

```text
Wrote C:\Users\Karol\Desktop\Pax Magnifica\docs\audit\2026-12-10\COMPONENT_WINDOWS.md
```

`uv run ruff check src/audit/component_windows.py tests/test_component_windows.py`

```text
No issues found
```

`uv run mypy src/audit/component_windows.py tests/test_component_windows.py`

```text
No issues found
```

`uv run python -m src.audit`

```text
Wynik: OK (same ostrzezenia lub czysto)
```

`uv run pytest -q tests/test_tickets.py`

```text
6 passed in 0.42s
```

### Anti-vacuity

1. Reverted the no-HOLD conversion in `classify_point` (temporarily commented the block).
   - `tests/test_component_windows.py::test_scenario_components_have_the_claimed_class` failed at
     `tests/test_component_windows.py:155`: `assert 'rewind' == 'slips'`.
   - `tests/test_component_windows.py::test_hold_rewind_never_covers_a_component[official]` failed
     at `tests/test_component_windows.py:146`: `assert not [Window(... promissory_notes ...)]`.
   - `tests/test_component_windows.py::test_hold_rewind_never_covers_a_component[pax-1.0]` failed
     at the same assertion.
   - Restored; the QA run above is green.
2. Changed `EXTRA_RULES[("phase", "during")]` from gate `self` to `other`.
   - `test_scenario_components_have_the_claimed_class` failed at
     `tests/test_component_windows.py:165`: `assert 'slips' == 'holder-gated'` (`technologies:pa`).
   - Restored; the QA run above is green.

### Findings

The report's universe is 179 official / 202 PAX components with an **active** player-decision
channel (`offer` / `hand` / `now` / `button`); components whose only channels are `auto` / `mod` /
`rule` are counted only (Step 1). The ticket's "~245" counts all timed/gain components; the
difference is the decision-channel filter.

**HOLD covers action cards only.** `hold_rewind._cards_at` calls `action_cards.playability`; there
is no note/window-use rewind. Therefore the `rewind` class is empty by construction, and every
point that would be `rewind` for an action card is `slips` here. The API test proves the contrast:
`rescue` (action card) is in `/hold/candidates` while `stymie` (promissory note) is not.

First-pass counts (before the T-0307 `phase/start` pause, superseded by Attempt 2): official -
waits 146, holder-gated 12, rewind 0, slips 19, unreachable 2; PAX - waits 168, holder-gated 14,
rewind 0, slips 18, unreachable 2.

First-pass `slips` rows (superseded by Attempt 2; a `die roll` is marked as such):

| component | set | channel | timing text | closing step |
| --- | --- | --- | --- | --- |
| `promissory_notes:antivirus` | official | hand | At the start of a combat | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:scepter` | official | hand | At the start of the strategy phase | the first strategy pick - no HOLD cover |
| `promissory_notes:ms` | official | hand | At the start of the Sol player's turn | the subject's own turn begins (their action) - no HOLD cover |
| `promissory_notes:greyfire` | official | hand | At the start of a ground combat against 2 or more ground forces that are not controlled by the Yin | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:cavalry` | official | hand | At the start of a space combat against a player other than the Nomad | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:ambuscade` | official | hand | When 1 or more of your units make a roll for a unit ability | the unit ability roll resolves - a die roll and no HOLD cover |
| `promissory_notes:spynet` | official | hand | At the start of your turn | the subject's own turn begins (their action) - no HOLD cover |
| `leaders:hacancommander` | official | now | When you cast votes: | the next voter casts votes - no HOLD cover |
| `promissory_notes:raisethestandard` | official | hand | At the end of a combat | the combat closes - no HOLD cover |
| `promissory_notes:tekklar` | official | hand | At the start of an invasion combat | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:ra` | official | hand | After the Jol-Nar player researches a technology that is not a faction technology | the research resolves - no HOLD cover |
| `leaders:sardakkhero` | official | now | After you move ships into the active system: | the active player continues into combat or invasion - no HOLD cover |
| `promissory_notes:stymie` | official | hand | After another player moves ships into a system that contains 1 or more of your units | the active player continues into combat or invasion - no HOLD cover |
| `leaders:titansagent` | official | now | Before a hit would be assigned: | the assignment step ends - no HOLD cover |
| `promissory_notes:ragh` | official | hand | After you commit 1 or more units to land on a planet | the ground combat rolls - a die roll and no HOLD cover |
| `leaders:nomadagentthundarian` | official | now | After the "Roll Dice" step of combat: | the next combat step resolves - no HOLD cover |
| `promissory_notes:war_funding` | official | hand | After you and your opponent roll dice during space combat | the opponent's combat roll - a die roll and no HOLD cover |
| `promissory_notes:blackops` | official | hand | When you receive this card, if you are not the Firmament | the gain resolves - no HOLD cover |
| `promissory_notes:iff` | official | hand | At the start of your turn during the action phase | the subject's own turn begins (their action) - no HOLD cover |
| `promissory_notes:<color>_ps` | PAX | hand | When you cast votes | the next voter casts votes - no HOLD cover |
| `promissory_notes:antivirus` | PAX | hand | At the start of a combat round against a player other than the Nekro | the round's dice are rolled - a die roll and no HOLD cover |
| `promissory_notes:scepter` | official (also in PAX) | hand | At the start of the strategy phase | the first strategy pick - no HOLD cover |
| `promissory_notes:greyfire` | official (also in PAX) | hand | At the start of a ground combat against 2 or more ground forces not controlled by the Yin | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:cavalry` | official (also in PAX) | hand | At the start of a space combat against a player other than the Nomad | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:ambuscade` | PAX | hand | When 1 or more of your units make a roll for a unit ability against units not controlled by you | the unit ability roll resolves - a die roll and no HOLD cover |
| `leaders:hacancommander` | official (also in PAX) | now | When you cast votes: | the next voter casts votes - no HOLD cover |
| `promissory_notes:raisethestandard` | official (also in PAX) | hand | At the end of a combat | the combat closes - no HOLD cover |
| `promissory_notes:tekklar` | PAX | hand | At the start of a ground combat against a player other than the N'orr | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:ra` | official (also in PAX) | hand | After the Jol-Nar player researches a technology that is not a faction technology | the research resolves - no HOLD cover |
| `promissory_notes:stymie` | official (also in PAX) | hand | After another player moves ships into a system that contains 1 or more of your units | the active player continues into combat or invasion - no HOLD cover |
| `leaders:titansagent` | official (also in PAX) | now | Before a hit would be assigned: | the assignment step ends - no HOLD cover |
| `promissory_notes:pop` | PAX | hand | At the start of a round of space combat against a player other than the Mentak | the round's dice are rolled - a die roll and no HOLD cover |
| `promissory_notes:ragh` | PAX | hand | After you gain control of a planet other than Mecatol Rex that is not controlled by the Saar | the new controller's turn continues - no HOLD cover |
| `leaders:nomadagentthundarian` | official (also in PAX) | now | After the "Roll Dice" step of combat: | the next combat step resolves - no HOLD cover |
| `promissory_notes:war_funding` | PAX | hand | After you roll dice during space combat against a player other than the Letnev | the opponent's combat roll - a die roll and no HOLD cover |
| `promissory_notes:blackops` | official (also in PAX) | hand | When you receive this card, if you are not the Firmament | the gain resolves - no HOLD cover |
| `promissory_notes:malevolency` | PAX | hand | At the end of a tactical action | the holder's tactical action ends - no HOLD cover |

Every `unreachable` row:

| component | set | channel | why |
| --- | --- | --- | --- |
| `technologies:gr` | official | now | the data names no window `classify_window` recognises; the text says "before a player casts votes" |
| `technologies:htp` | official | button | the data names no window `classify_window` recognises; the text says "when 1 or more of your units use PRODUCTION" |
| `technologies:gr` | official (also in PAX) | now | same as official |
| `promissory_notes:fires` | PAX | hand | no window provider opens this note (`timing_reach.dead_hand`); its PAX effect is a MODIFY that never plays from hand (T-0280) - false positive |

### Deviations / open questions for the director

- The ticket asked for one API `rewind` scenario. No non-action-card channel has a HOLD net, so
  there is no rewind row to test. The `stymie` API test instead proves the contrast in one window:
  the action card `rescue` appears in `/hold/candidates`, the note does not. This is the "before"
  picture T-0310/T-0307 can move.
- `technologies:htp` / `gr` are `unreachable` because the engine's `classify_window` does not
  recognise their first clause (the cards are usable through a button/window in the UI text). This
  is a data/classifier gap, not an engine refusal; a fix ticket can add the point or a pause.
- PAX `promissory_notes:gift` has no hand channel in `timing_reach` (the PAX text replaces the
  window with one `classify_window` cannot map), so it is not a row; it is listed in the report's
  `timing_reach` coverage gaps.
- Inactive variant hooks are filtered out of the universe (`variant_active_for`,
  `_active_window_use`, `ability_for`); this is why e.g. `relics:codex` (official ACTION relic with
  only an inactive Absol offer) is not listed as a component window at all.

### Attempt 2 - reviewer SHOULD_FIX + NIT

**SHOULD_FIX (determinism).** `universe()` returned a dict built from the `wanted` set, so the row
order (and 321 report lines) depended on `PYTHONHASHSEED`. Fixed:

- `universe()` now sorts the keys by `(entry.kind, key)` before building the dict; every table
  inherits that stable order.
- The note-provider list is sorted by `(where, function)` before `cards._selected`, so provider
  phase/attribution does not depend on filesystem scan order.
- New test `test_report_is_independent_of_hash_seed` runs
  `python -c "render_markdown(_analyse_all())"` twice in subprocesses with `PYTHONHASHSEED=0` and
  `1` and asserts identical output.
- Anti-vacuity: temporarily reverted `universe()` to the unordered set return; the new test failed
  at `tests/test_component_windows.py:193` (`assert '# Component ...' == '# Component ...'`,
  816-line diff). Restored; the suite is green.

**NIT (wording).** The module and report method now say auto/mod/rule components "act on their own
and are not listed" (they are not counted anywhere). No code path changed.

**Tree note (intermediate, superseded by Attempt 3).** While this ticket was in review, the shared
tree briefly had an unconditional `phase/start` protective pause; `promissory_notes:scepter`
moved to `waits` then. The committed T-0307 `GATED_BY_PHASE` makes that pause agenda-only, so
`scepter` (strategy-phase start) is `slips` again in Attempt 3.

**Current QA (after Attempt 2):**

```text
uv run pytest -q tests/test_component_windows.py tests/test_timing_reach.py
29 passed in 218.66s

uv run python -m src.audit.component_windows --write
Wrote ...\docs\audit\2026-12-10\COMPONENT_WINDOWS.md

uv run ruff check src/audit/component_windows.py tests/test_component_windows.py
No issues found

uv run mypy src/audit/component_windows.py tests/test_component_windows.py
No issues found

uv run python -m src.audit
Wynik: OK (same ostrzezenia lub czysto)

uv run pytest -q tests/test_tickets.py
6 passed in 0.38s
```

Determinism check (two `--write` runs, same file):
`SHA256 2F1726715EAF1F393DA05C4E11667A462E7AC3006EB0A37E3FA252A3F13F4711` both times.
`git diff --stat docs/audit/2026-12-10` is empty because the report is a new untracked file; the
identical SHA256 is the evidence. 19 component tests (including the determinism test) passed.

**Current counts:** official 179 - waits 147, holder-gated 12, rewind 0, slips 18, unreachable 2;
PAX 202 - waits 169, holder-gated 14, rewind 0, slips 17, unreachable 2.

Current `slips`:

| component | set | channel | timing text | closing step |
| --- | --- | --- | --- | --- |
| `promissory_notes:blackops` | official | hand | When you receive this card, if you are not the Firmament | the gain resolves - no HOLD cover |
| `leaders:hacancommander` | official | now | When you cast votes: | the next voter casts votes - no HOLD cover |
| `leaders:nomadagentthundarian` | official | now | After the "Roll Dice" step of combat: | the next combat step resolves - no HOLD cover |
| `leaders:sardakkhero` | official | now | After you move ships into the active system: | the active player continues into combat or invasion - no HOLD cover |
| `leaders:titansagent` | official | now | Before a hit would be assigned: | the assignment step ends - no HOLD cover |
| `promissory_notes:ambuscade` | official | hand | When 1 or more of your units make a roll for a unit ability | the unit ability roll resolves - a die roll and no HOLD cover |
| `promissory_notes:antivirus` | official | hand | At the start of a combat | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:cavalry` | official | hand | At the start of a space combat against a player other than the Nomad | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:greyfire` | official | hand | At the start of a ground combat against 2 or more ground forces that are not controlled by the Yin | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:iff` | official | hand | At the start of your turn during the action phase | the subject's own turn begins (their action) - no HOLD cover |
| `promissory_notes:ms` | official | hand | At the start of the Sol player's turn | the subject's own turn begins (their action) - no HOLD cover |
| `promissory_notes:ra` | official | hand | After the Jol-Nar player researches a technology that is not a faction technology | the research resolves - no HOLD cover |
| `promissory_notes:ragh` | official | hand | After you commit 1 or more units to land on a planet | the ground combat rolls - a die roll and no HOLD cover |
| `promissory_notes:raisethestandard` | official | hand | At the end of a combat | the combat closes - no HOLD cover |
| `promissory_notes:spynet` | official | hand | At the start of your turn | the subject's own turn begins (their action) - no HOLD cover |
| `promissory_notes:stymie` | official | hand | After another player moves ships into a system that contains 1 or more of your units | the active player continues into combat or invasion - no HOLD cover |
| `promissory_notes:tekklar` | official | hand | At the start of an invasion combat | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:war_funding` | official | hand | After you and your opponent roll dice during space combat | the opponent's combat roll - a die roll and no HOLD cover |
| `promissory_notes:blackops` | official (also in PAX) | hand | When you receive this card, if you are not the Firmament | the gain resolves - no HOLD cover |
| `leaders:hacancommander` | official (also in PAX) | now | When you cast votes: | the next voter casts votes - no HOLD cover |
| `leaders:nomadagentthundarian` | official (also in PAX) | now | After the "Roll Dice" step of combat: | the next combat step resolves - no HOLD cover |
| `leaders:titansagent` | official (also in PAX) | now | Before a hit would be assigned: | the assignment step ends - no HOLD cover |
| `promissory_notes:<color>_ps` | PAX | hand | When you cast votes | the next voter casts votes - no HOLD cover |
| `promissory_notes:ambuscade` | PAX | hand | When 1 or more of your units make a roll for a unit ability against units not controlled by you | the unit ability roll resolves - a die roll and no HOLD cover |
| `promissory_notes:antivirus` | PAX | hand | At the start of a combat round against a player other than the Nekro | the round's dice are rolled - a die roll and no HOLD cover |
| `promissory_notes:cavalry` | official (also in PAX) | hand | At the start of a space combat against a player other than the Nomad | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:greyfire` | official (also in PAX) | hand | At the start of a ground combat against 2 or more ground forces not controlled by the Yin | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:malevolency` | PAX | hand | At the end of a tactical action | the holder's tactical action ends - no HOLD cover |
| `promissory_notes:pop` | PAX | hand | At the start of a round of space combat against a player other than the Mentak | the round's dice are rolled - a die roll and no HOLD cover |
| `promissory_notes:ra` | official (also in PAX) | hand | After the Jol-Nar player researches a technology that is not a faction technology | the research resolves - no HOLD cover |
| `promissory_notes:ragh` | PAX | hand | After you gain control of a planet other than Mecatol Rex that is not controlled by the Saar | the new controller's turn continues - no HOLD cover |
| `promissory_notes:raisethestandard` | official (also in PAX) | hand | At the end of a combat | the combat closes - no HOLD cover |
| `promissory_notes:stymie` | official (also in PAX) | hand | After another player moves ships into a system that contains 1 or more of your units | the active player continues into combat or invasion - no HOLD cover |
| `promissory_notes:tekklar` | PAX | hand | At the start of a ground combat against a player other than the N'orr | the first combat round is rolled - a die roll and no HOLD cover |
| `promissory_notes:war_funding` | PAX | hand | After you roll dice during space combat against a player other than the Letnev | the opponent's combat roll - a die roll and no HOLD cover |

Current `unreachable`: `technologies:gr` (official + PAX), `technologies:htp` (official),
`promissory_notes:fires` (PAX, T-0280 false positive).

### Attempt 3 - T-0307 committed (`phase/start` is agenda-only)

T-0307 (903b2a8f) changed the shared `_point_class` to
`pause_gated(point, provider_phase)` with `GATED_BY_PHASE = {("phase", "start"): "agenda"}`.
The old `test_pause_points_come_from_reaction_pause` probed `(phase, start)` with no phase and
expected `waits`; it now correctly gets `slips`. That probe was untruthful: the strategy-phase
start is not protected, only the agenda reveal is.

Fixed in our test only (no production change in `src/audit/component_windows.py`):

- the pause test passes `phase=cards.GATED_BY_PHASE.get(point, "")`;
- new `test_phase_start_pause_is_agenda_only` proves `agenda` -> `waits`, `strategy` -> `slips`;
- the scenario test asserts `promissory_notes:scepter` -> `slips` (strategy start, no pause).

The Attempt 2 counts/list were the intermediate un-gated engine; they are superseded. The
first-pass `slips` table above is current again (with `scepter`). Current counts:

- official 179 - waits 146, holder-gated 12, rewind 0, slips 19, unreachable 2;
- PAX 202 - waits 168, holder-gated 14, rewind 0, slips 18, unreachable 2.

Current QA:

```text
uv run pytest -q tests/test_component_windows.py tests/test_timing_reach.py
30 passed in 148.78s

uv run python -m src.audit.component_windows --write
Wrote ...\docs\audit\2026-12-10\COMPONENT_WINDOWS.md

uv run ruff check src/audit/component_windows.py tests/test_component_windows.py
No issues found

uv run mypy src/audit/component_windows.py tests/test_component_windows.py
No issues found

uv run python -m src.audit
Wynik: OK (same ostrzezenia lub czysto)

uv run pytest -q tests/test_tickets.py
6 passed in 0.37s
```

Two `--write` runs on HEAD are byte-identical:
`SHA256 1868A251377236D42AE33CDDB13F61D67C37F00C1103AAD088BB80200E7B199E` both times.
`git diff --stat docs/audit/2026-12-10` is empty (new untracked file); the SHA256 is the check.
There is no production anti-vacuity to run: this attempt changes only the audit's probe. The old
probe failed exactly because it omitted the phase (`slips != waits`); the new tests pin both sides
of `GATED_BY_PHASE`.
