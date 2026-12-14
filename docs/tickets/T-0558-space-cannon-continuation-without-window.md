---
id: T-0558
title: Space Cannon hit assignment finishes correctly after a destruction pause (no assert on a missing window)
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

When a Space Cannon hit destroys a ship whose owner gets a destruction offer (e.g. a "when destroyed" ability) and
answers it, the Space Cannon step continues to the next shooter / capacity check instead of crashing on
`assert state.pending_window is not None`.

## Context

- Source: `docs/audit/2026-12-14/STALE_DUMPS.md` section R3 (dump pax/combat seed 45, round 8 ACTION, p3 Jol-Nar
  deciding whether to use an ability). Trace: `core/destruction.py:421 resume` ->
  `core/space_cannon.py:1222 _assign_continuation` -> `:1277 _finish_assign` -> `assert state.pending_window is not None`.
- `src/core/space_cannon.py:1195-1208` pauses with `destruction.destroy(..., resume=data)`; `:1214-1281` the
  continuation and `_finish_assign`, which writes the log into `state.pending_window.context` and calls
  `_advance(state)`.
- `src/core/destruction.py:387-422` `resume` runs the continuation after the offer is answered.
- Root cause is not known yet: something between the pause and the resume closes or replaces the Space Cannon
  window (another offer resolution, a capacity window, a reaction pause, `timing.set_pending_window`). Find it from
  the replay before changing anything. Do NOT just replace the `assert` with `return state` - that would silently
  drop the rest of the Space Cannon step (other shooters, capacity).

## Steps

1. Replay the dump with a breakpoint / temporary print at `space_cannon.py:1195` and `:1277`: record which window
   was pending at the pause, what replaced or cleared it, and by which call. Write the finding in `## Result`.
2. Fix at the cause in `src/core/space_cannon.py` (and, only if the cause is there, `src/core/destruction.py`): the
   Space Cannon window must survive the destruction pause, or the continuation must reopen/locate the correct
   window and continue the same step. Keep `_finish_assign` failing loudly on a genuinely impossible state.
3. `tests/test_space_cannon.py` (next to its existing destruction-offer cases - `grep -rn "destruction" tests/test_space_cannon.py`):
   reproduce the minimal sequence from step 1 (Space Cannon hit -> destruction offer -> answer) and assert the step
   finishes with the next shooter / capacity, log entry carrying `destroyed` / `sustained`.
4. Replay the dump; it must get past round 8.

## Done when

- The minimal scenario test is red on HEAD (AssertionError) and green after; replay passes the old crash.
- `## Result` names the root cause in one or two sentences.

## QA

```bash
uv run pytest -q tests/test_space_cannon.py tests/test_battle.py
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_combat_seed45.json
uv run ruff check src/core/space_cannon.py src/core/destruction.py
uv run mypy src/core/space_cannon.py src/core/destruction.py
```

## Out of scope

- Space Cannon rules (R38) and Jol-Nar abilities themselves; R1 (T-0556), R2 (T-0557).

## Result

Root cause: during the destruction pause the already-assigned hits stay in the Space Cannon window context, so a pending-hits reaction answered in between (Agnlan Oln's `reroll_pending` — p3 Jol-Nar in the dump — or Maneuvering Jets' `cancel_pending_hits`) rewrites them and `_advance_in_place` advances/closes the Space Cannon window; when the destruction offer is then answered, `_assign_continuation` -> `_finish_assign` finds no Space Cannon window and asserts. Instrumented replay note: on current HEAD the seed-45 replay no longer crashes (dump predates the T-0556/T-0557 commits that changed the replay path; the instrumented run showed both paused assignments resuming with the Space Cannon window present and finished round 9) — the mechanism above is proven by the minimal scenario instead.

Changed files:
- `src/core/space_cannon.py` — `_hits_already_assigned(state)` (pause record carries this step's `space_cannon:assign` tag) guards `cancel_pending_hits` and `reroll_pending`: both raise `ValueError("The Space Cannon hits are already assigned - answer the destruction offer first.")` while the assignment is paused. The assert in `_finish_assign` stays.
- `tests/test_space_cannon.py` — `test_destruction_pause_survives_pending_hits_reactions`: 1-hit Space Cannon -> assign a destroyer loss -> Metali Void Shielding pause -> reroll/cancel both refuse -> decline the offer -> step finishes (window closed, log `destroyed`/`sustained`, ship removed).
- `src/core/destruction.py` unchanged (cause was in Space Cannon, not the pause machinery).

### Anti-vacuity

- Without the fix (guards removed, test kept): `FAILED ... test_destruction_pause_survives_pending_hits_reactions` — `Failed: DID NOT RAISE ValueError` at the reroll assertion (`tests/test_space_cannon.py:501`); the same sequence on HEAD advances/closes the window under the paused assignment (the dump's `assert state.pending_window is not None` in `_finish_assign`).
- With the fix restored: `1 passed`.

QA:
- `uv run pytest -q tests/test_space_cannon.py tests/test_battle.py` — 53 passed.
- `uv run ruff check src/core/space_cannon.py tests/test_space_cannon.py` (+ `destruction.py`) — no issues.
- `uv run mypy src/core/space_cannon.py tests/test_space_cannon.py` (+ `destruction.py`) — no issues.
- `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_combat_seed45.json` (post-fix) — `OK seed=45 combat players=5 round=9 steps=1407, 0 failed` (past round 8; exit 0). Same result pre-fix on current HEAD due to the path drift noted above; the fix's proof is the minimal scenario test.

### Attempt 2

Reviewer SHOULD_FIX addressed: the refused reactions are no longer *offered* during the pause.

- `src/core/space_cannon.py` — central `pending_hits()` now returns `None` while `_hits_already_assigned(state)` (helper + `_ASSIGN_TAG` moved above it). Checked every `pending_hits()` consumer: the continuation path (`_assign_continuation` / `_finish_assign` / `destruction.resume`) never calls it; `assign_hits` refuses any pause up front; after-roll providers (`offense_windows`, `_mjets_ready`, `_scramble_ready`, Agnlan Oln `pending_unit_roll`, Tellurian `pending_hit_targets`) key on non-None and stop offering at once. The `cancel_pending_hits` / `reroll_pending` guards stay. `_require_turn` gained the pause check so fire/pass stay blocked (previously blocked via pending hits) — this also keeps deal-term execution blocked.
- Provider touches (only where `pending_hits() -> None` would *enable* offering during the pause, so the central change alone was not safe there): `reactions_invasion.unit_ability_roll_windows` gains `state.pending_destruction is None` (its pre-roll trigger is pending-hits-is-None); `deal_terms._require_cannon_decision` also refuses while any destruction pause is pending.
- Test extended: in the paused state `pending_hits()` is None, `action_cards.playability` is False for `mjets1` and `scramble` for both players (True for mjets1/p1 before assignment), `jolnar.pending_unit_roll` is None and `titans.pending_hit_targets` is empty.
- Anti-vacuity (attempt 2): with only the `pending_hits()` early-return removed (effect guards kept) the extended test is red — `AssertionError` at `space_cannon.pending_hits(paused) is None` (test line 508; playability likewise True again per the reviewer's probe). Restored → green.
- NIT: `docs/rules/R38.md` gained the S8 note (reroll/cancel windows close once hits are assigned, even during a destruction pause), citing the Maneuvering Jets window in `assets/data/action_cards/action_cards.json` and `R_rerolls.md:12`; ticket's R77 mention fixed to R38.

QA (attempt 2): `uv run pytest -q tests/test_space_cannon.py tests/test_battle.py tests/factions/test_jolnar.py tests/factions/test_titans.py` — 136 passed; `tests/test_reactions_invasion.py` — 39 passed; ruff + mypy clean on all changed files. No fuzz replay (per instructions).

### Attempt 3

One public predicate `space_cannon.assignment_paused(state)` (renamed from `_hits_already_assigned`, which it now replaces everywhere in the module) is used at every surface that flipped with attempt 2's `pending_hits() -> None`. Each point was probed before the fix and toggled after it (fix off → test red → restored → green); probes: paused state offered `space_cannon_pass/fire` to p2, wait reasons named p2, and `_note_crash_site` saw `pending_destruction=False, pending_hits=PendingHits(...)` (stale context) during `destruction.resume`'s removal.

1. Engine (`src/engine/legal_tactical.py:1340`): `space_cannon_window` returns `[]` while `assignment_paused` — the destruction-offer answer (enumerated with the offers) is the only legal decision. Test: roller p2 gets no `space_cannon_pass/fire/assign`; owner p1 still gets `offer_accept`/`offer_decline` (in `test_destruction_pause_survives_pending_hits_reactions`). Toggle: removing the early return → red.
2. UI/API: `SpaceCannonPanelResponse.paused` (default False, `src/api/schemas/combat.py:129`) set from `assignment_paused` in `_build_panel` (`src/api/routers/space_cannon.py:176`); frontend type gains `paused` (`boardQueries.ts`) and `spaceCannonRole` returns `"wait"` when paused (no fire/pass controls). Tests: `test_panel_reports_paused_during_destruction_pause` (paused True + pending None vs False before) and vitest "paused assignment: the current shooter waits instead of firing". Toggles: router `paused=False` → panel test red; role check removed → vitest red (role was `"fire"`).
3. Crash Landing: `_note_crash_site` suppression aligned to `space_cannon.pending_hits()` (`unit_ops._space_cannon_hit_pending`, local import; raw-context check and the unused `WindowType` import removed). Probe showed alignment alone cannot record at removal time — `destruction.resume` clears `pending_destruction` *before* `_remove_reported`, so during removal `assignment_paused` is False and the stale context hits make `pending_hits()` non-None again. So `_finish_assign`, on the resumed path (`destruction.RESUMED_KEY`), notes the crash site right after stripping the hits and advancing (`unit_ops.note_crash_site`, new public wrapper) — same call stack, before any player action; non-paused assignments keep the old suppression (no second window). Test: `test_destruction_pause_decline_records_crash_site` — last ship destroyer + 2 infantry in orbit on system 20 (101/Vefut II; the 000 tile is Mecatol-only), Metali pause, decline → `crash_site` set (`forces == {"infantry": 2}`) and `reaction_cards.available(..., "crashlanding")` is True. Toggle: disabling the resumed note → red (`crash_site is None`).
4. Wait reason (`src/core/actor.py:362`): the Space Cannon branch skips its reason while `assignment_paused` (the destruction-offer reason from `_offer_waits` remains). Test: `test_space_cannon_pause_waits_on_the_offer_not_the_shooter` in `tests/test_wait_reasons.py` — no `(p2, space_cannon)` / `(p1, assign_hits)`, `(p1, decide)` present. Toggle → red.

QA (attempt 3): `uv run pytest -q tests/test_space_cannon.py tests/test_battle.py tests/test_reactions_invasion.py tests/factions/test_jolnar.py tests/factions/test_titans.py tests/test_wait_reasons.py tests/test_unit_ops.py` — 220 passed; `tests/engine/test_legal_windows.py` — 47 passed; crash-landing suites `tests/test_hold_rewind.py -k crash` and `tests/factions/test_flows_action_cards.py -k crash_landing` — passed. Ruff + mypy clean on all changed `.py` files. Frontend: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint` on the three changed files clean; `npx vitest --run src/domains/game-shell/components/TacticalActionWindow` — 19 passed.


### Orchestrator verification

- Reviewer (Muse Ember), attempt 3: CHANGES_REQUESTED on one residual surface only - `SpaceCannonStepPanel.tsx`
  still renders the fire / pass controls while `paused` (clicks 422). Engine legal, wait reason, Crash Landing,
  panel role and the reroll / cancel offers were probe-verified fixed. Rework limit reached; user decision
  2026-12-14: commit as is, the panel goes to T-0575.
- QA rerun: space cannon + battle + reactions_invasion + jolnar + titans + wait_reasons + unit_ops + legal_windows +
  hold_rewind + flows_action_cards + actor_guard 695 passed; ruff and mypy clean (10 files); frontend tsc, eslint
  clean, vitest TacticalActionWindow 19 passed. One Polish comment translated.
- Backend restart needed: new `paused` field in the Space Cannon panel payload.
