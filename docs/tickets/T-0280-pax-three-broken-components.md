---
id: T-0280
title: PAX - the last three "broken" components reach the player (Ggrocuto Rinn, Fires of the Gashlai, Gift of Prescience)
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

In a PAX game a player who holds Ggrocuto Rinn (Xxcha agent), the Fires of the Gashlai promissory note or the
Gift of Prescience promissory note can actually use it: the offer/window pops up at the moment the card says,
or the passive effect applies on its own. After this ticket the PAX compliance report shows **0 broken**.

## Context

- Source: `docs/audit/2026-12-09/COMPLIANCE_PAX.md` "Broken (3)" lines 84, 90, 91. Official has 0 broken.
  - `xxchaagent` Ggrocuto Rinn: effect + inputs + flow exist, `Channel: none` ("effect with a window and no
    channel").
  - `fires` Fires of the Gashlai: provider `technology.research/when`, channel `auto+hand+mod`, "hand window never
    opened".
  - `gift` Gift of Prescience: no provider, channel `auto`, "hand window never opened". Its text is a "when you
    receive this card" placement, likely passive - may be a false positive of the sweep.
- Card text: `assets/` (PAX content set, `assets/config/pax.json`); rulings `docs/rules_pax/` (leaders,
  promissory notes) and `docs/rules_tirules/F_xxcha.md`, `F_muaat.md`, `F_naalu.md`. Run
  `uv run python -m tests.rulings xxcha` (and `muaat`, `naalu`) before coding; never code from memory.
- Sweep logic: `src/audit/compliance_sweep.py` (how `Channel` and "hand window never opened" are decided).
- Guards: `tests/factions/test_flow_coverage.py` (each usable component needs an API flow in
  `tests/factions/test_flows_<faction>.py`), `tests/test_ruling_coverage.py`, `tests/test_activity.py`.

## Steps

1. For each of the three: find the real path in a PAX game (API flow scenario). Write in `## Result` whether it
   was a real gap (player never gets it) or a sweep false positive (works, the sweep cannot see the channel).
2. Real gap -> fix in core (hook/offer registration per `docs/ARCHITEKTURA_KODU.md` §3a) + a flow scenario in
   `tests/factions/test_flows_<faction>.py` that plays it through the API under `--content pax`.
3. False positive -> fix the classification in `src/audit/compliance_sweep.py` (narrowly, for the reason found)
   and add a case to its test.
4. Regenerate: `uv run python -m src.audit.compliance_sweep --write`; PAX `broken` = 0, official stays 0.

## Done when

- `docs/audit/2026-12-09/COMPLIANCE_PAX.md` (regenerated) shows broken 0; official broken 0.
- Each of the three has a passing API flow scenario under PAX content.

## QA

```bash
uv run pytest -q tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_activity.py tests/test_compliance_sweep.py
uv run pytest -q tests/factions -k "xxcha or muaat or naalu"
uv run python -m src.audit.compliance_sweep --write
uv run ruff check src tests
uv run mypy src/audit/compliance_sweep.py
```

## Out of scope

- The "untested" rows (158 official, 177 PAX) - separate batches by faction.
- Trailer files; T-0273 / T-0276 files.

## Result

### Step 1 - verdict for each of the three

All three are **sweep false positives**, not gameplay gaps: the engine already reaches the player,
but `timing_reach` models only the official registration tables and the hand-play shape.

| Component | Verdict | Why the sweep read it as broken |
|---|---|---|
| `leaders:xxchaagent` Ggrocuto Rinn | false positive | The PAX text opens with "At any time:", so it is a `faction_components.window_use(..., variant=BLACK_SPECTRUM, standing=True)`, not an ACTION. `timing_reach` enumerates only the official `_WINDOW_USES`, so the `now` channel never appeared and the row read "effect with a window and no channel". The API already offered it (`/faction-component/playable`, `/available-now`) in the PAX flows written in T-0117. |
| `promissory_notes:fires` Fires of the Gashlai | false positive | `docs/rules_pax/C_promissory_notes.md` (fires-of-the-gashlai/4): "It has no manual play action; the free-ignore hook runs while the holder keeps the note." The effect is a `MODIFY` on `technology.free_prerequisite_ignores` plus the return hook on `technology.research/after`; the note is never played from the hand, so "hand window never opened" describes a window the card does not have. |
| `promissory_notes:gift` Gift of Prescience | false positive | fires-of-the-gashlai's twin: `promissory_play.place_on_receive(GIFT)` places it faceup in the play area on receipt and `window_override(GIFT, [])` declares no reaction window, so the note has no hand window at all ("unrecognised window" entry) and its hooks (phase end, turn end, receipt, return) run on their own. |

No rule was missing and no stat was guessed: the card texts came from
`assets/data/{leaders,promissory_notes}/black_spectrum.json`, the PAX rulings from
`docs/rules_pax/C_promissory_notes.md`, `docs/rules_pax/C_leaders.md` and
`docs/rules_tirules/F_xxcha.md` / `F_muaat.md` / `F_naalu.md`; the contract was previewed with
`uv run python -m tests.rulings xxcha|muaat|naalu`.

### Step 3 - classification fix (no core change)

`src/audit/compliance_sweep.py` gained `_window_use_keys` / `_runs_without_a_hand_play` /
`_apply_reach`, called right after `timing_reach.analyse`:

* a `window_use` registered for the version in play is the `now` channel - asked of
  `faction_components._active_keys`, the engine's own gate, never re-read from the card text;
* a dead hand window whose component already reaches the player through another channel (a
  passive note) is not a dead card.

Nothing in `src/core/` changed (the fix is audit-only; `git diff -- src/core` is empty).
`tests/test_compliance_sweep.py::test_a_faction_referenced_gap_is_broken` required at least one
broken PAX row - exactly the three false positives - so it is replaced by
`test_pax_shapes_the_static_window_analysis_could_not_see_are_ok`, which pins the three keys, their
channels and `broken == 0` for the PAX set (the ticket's goal).

### Flows (Step 2 / Done when)

* `tests/factions/test_flows_muaat.py::test_pax_fires_of_the_gashlai_runs_while_the_note_is_held` -
  PAX, the note in a rival's hand, the Technology primary researches `ws` (War Sun, 3 red
  prerequisites) through `/strategy/primary-step`; asserts the research, the return to Muaat and
  the Activity entry "ignored the war sun upgrade's prerequisites".
* `tests/factions/test_flows_naalu.py::test_pax_gift_of_prescience_is_placed_on_receipt` - PAX, the
  note given away in a real transaction, asserts it lands in `promissory_notes_in_play`, the
  `initiative.zero_token` goes to the holder and the note returns to Naalu at the end of the status
  phase.
* `tests/factions/test_flows_xxcha.py::test_pax_ggrocuto_readies_any_planet` - now also asserts the
  "available now" channel (`f"{me}:xxchaagent" in flow.available()`); the action itself was
  already covered by two PAX flows (T-0117).
* `tests/pax_rulings_status.json`: the `todo` entries the flows now cite are gone
  (fires-of-the-gashlai 1-4, gift-of-prescience 3/5/7); rows become `@pax_ruling` citations.

### Files

* `src/audit/compliance_sweep.py` (+ docstring bullet)
* `tests/test_compliance_sweep.py`
* `tests/factions/test_flows_muaat.py`, `test_flows_naalu.py`, `test_flows_xxcha.py`
* `tests/pax_rulings_status.json`
* `docs/audit/2026-12-09/COMPLIANCE_PAX.md` (regenerated; official report byte-identical)

### QA (real output)

* `uv run pytest -q tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_activity.py tests/test_compliance_sweep.py` - **173 passed**
* `uv run pytest -q tests/factions -k "xxcha or muaat or naalu"` - **193 passed, 1725 deselected**
* `uv run pytest -q tests/factions/test_flows_pax_notes.py tests/test_pax_promissory_notes.py tests/test_timing_reach.py` (extra, adjacent) - **74 passed**
* `uv run pytest -q tests/test_pax_ruling_coverage.py` - **5 passed**
* `uv run python -m src.audit.compliance_sweep --write` - PAX `broken 0` (ok 560, untested 177); official `broken 0` (ok 568, untested 158); dead hooks 0 / dead hand cards 0 / dead effects 0 in PAX (was 0/2/1).
* `uv run ruff check src tests` - **All checks passed!**
* `uv run mypy src/audit/compliance_sweep.py` - **Success: no issues found in 1 source file**

Skipped: the full suite and `tests/engine/` (untouched multi-round simulation), frontend QA (backend
and audit only).

### Anti-vacuity

1. Sweep fix: `_apply_reach(registry, reach)` commented out in `collect` ->
   `test_pax_shapes_the_static_window_analysis_could_not_see_are_ok` failed at
   `assert set(channels) <= set(row.channels)` (`('leaders:xxchaagent', ())`), restored -> green.
2. Fires flow: `_fires_ignores` returned `0` -> the test failed at
   `/strategy/primary-step` with `422 "Prerequisites not met for War Sun: missing 3x warfare, 1x
   cybernetic."`, restored -> green.
3. Gift flow: `promissory_play.place_on_receive(GIFT, variant=PAX)` commented out -> the test failed
   at `assert "gift" in state["players"][flow.other]["promissory_notes_in_play"]`, restored -> green.
4. Ggrocuto channel: the `@faction_components.window_use(...)` decorator commented out -> both PAX
   Ggrocuto flows failed (`Passive - it works on its own...`), restored -> green.

All reverts were made by editing my own files with the edit tool and restored in place; no
`git stash` / `checkout` / `reset`.

### Open questions

None. No `⚠️ ASSUMPTION` was needed: every behaviour tested is stated in
`docs/rules_pax/C_promissory_notes.md` and the PAX card data.

### Attempt 2 (review: CHANGES_REQUESTED)

**Review finding - the hand-window exemption was too broad.** The Step 3 bullet above described
`_runs_without_a_hand_play` ("any non-`hand@` channel"); it is removed. `_apply_reach` now drops a
`dead_hand` entry only through `_note_applies_itself(registry, reach, key)`, which requires all of:

1. the key is a **promissory note** (an action card or a relic with a dead hand window stays
   broken, whatever `mod@` channel it has - `mod@` is not a fired-pair check in
   `timing_reach.py:158-161`);
2. the note already reaches the player on a channel other than `hand@` (auto / offer / mod);
3. that channel comes from the note's **own held/placed mechanism**: `place_on_receive` (PAX Gift
   of Prescience) or a hook registered on the note's own source and active for the version in play
   (`hook.covers == key` + `variant_active_for` - PAX Fires of the Gashlai).

An id the catalog does not know is never exempt (`_note_templates` guard).

**New tests (synthetic, no real-data dependency).**

* `test_only_a_held_or_placed_note_excuses_a_dead_hand_window` - a non-note key and an unknown
  note key, each with only a `mod@` channel and a dead hand window, stay in `dead_hand`;
* `test_a_pax_note_without_a_hand_play_is_excused` - the positive side: fire/gift dead windows
  are dropped;
* `test_a_dead_window_is_broken` - pins the `dead is not None -> BROKEN` branch of `_classify`
  (`compliance_sweep.py:834`), since `test_broken_rows_are_specific` now iterates zero rows.

**NITs.**

* `tests/factions/test_flows_muaat.py` now asserts the negative half of fires-of-the-gashlai/4 -
  before the research, `/promissory/playable` reports the note **not playable** (no manual play
  action; the hook runs while held);
* `tests/test_pax_promissory_notes.py::test_gaining_the_war_sun_upgrade_does_not_use_fires` pins the
  negative half of fires-of-the-gashlai/1: `technology.grant_technology` (a gain, not a research)
  leaves the note in the holder's hand. The `@pax_ruling` list stays at 1-4, now both halves each.

**QA after the rework.**

* `uv run pytest -q tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_activity.py tests/test_compliance_sweep.py` - **176 passed**
* `uv run pytest -q tests/factions -k "xxcha or muaat or naalu"` - **193 passed, 1725 deselected**
* `uv run pytest -q tests/test_pax_promissory_notes.py tests/test_pax_ruling_coverage.py tests/test_timing_reach.py tests/factions/test_flows_pax_notes.py` - **80 passed**
* `uv run python -m src.audit.compliance_sweep --write` - PAX **broken 0** (ok 560, untested 177,
  dead hand cards 0); official **broken 0** (dead hand cards 0); the official report is
  byte-identical, the PAX diff is the same 8/19 lines as in Attempt 1.
* `uv run ruff check src tests` - **All checks passed!**
* `uv run mypy src/audit/compliance_sweep.py` - **Success: no issues found in 1 source file**

**Anti-vacuity for the rework.** The old broad rule was put back into `_apply_reach` on purpose:
`test_only_a_held_or_placed_note_excuses_a_dead_hand_window` failed at
`assert "action_cards:audit_probe @ ('turn', 'end')" in reach.dead_hand` (`in []`), i.e. the broad
rule hid the non-note dead window exactly as the review said; restored to `_note_applies_itself`
-> green. Attempt 1's four anti-vacuity runs still hold (the three PAX keys and their flows are
unchanged by the rework).

Files added in Attempt 2: `tests/test_pax_promissory_notes.py` (one unit test). Everything else is
the Attempt 1 list; no `src/core/` change, still audit-only.


