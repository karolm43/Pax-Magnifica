---
id: T-0912
title: Hunt for hidden bugs of four kinds in the rules engine - report and failing tests, no fixes
status: done
owner: builder
scope: backend
created: 2026-12-24
---

## Goal

We know which old bugs of four kinds are still in the game, each one shown by a test, before friends play online. Nothing changes for the player in this ticket; the
fixes are separate tickets.

## Context

- Why: the release gate says 0 broken cards (`docs/audit/GATE.md`, row B) and the comparison of texts with code found no mismatch (`docs/audit/text_vs_code_v3/SUMMARY.md`), and still the reviews of
  2026-12-24 met old bugs. Those checks look at one card alone. The bugs sat where two things meet.
- The four kinds, each with the case that was really found:
  - **A. Wrong moment.** An effect answers an event in a phase, turn or for a player its text does not name. Case: Checks and Balances "Against" (T-0910).
  - **B. Hidden information too early.** A form, reason, label or list shows another hand, a deck or a secret objective before the effect resolves, or to the wrong player. Case: Lie in Wait (T-0910).
  - **C. The same rule written twice.** A second calculation beside the central one gives a different answer. Cases: payment pickers (T-0910), the second research (T-0911).
  - **D. Twice in a row.** The second use in the same window, turn or resolution works on facts from before the first. Case: the second research (T-0911).
- Size: about 526 `@on_event` handlers and 172 `register_effect_inputs` in `src/core/`. Kinds A and B can be walked by a test; C and D need reading.
- Authority: `docs/rules_tirules/`, card texts in `assets/`; a doubt is written down as a question, never decided from memory.
- Tools that exist: the walk over all action cards in `tests/test_card_hold.py`, `uv run python -m src.audit.timing_catalog`, `uv run python -m src.audit.hook_coverage`, `src/core/visibility.py`,
  `graphify affected <symbol>`.
- Official content decides (v1). A find in PAX content is listed in a separate table.

## Steps

1. `+tests/test_hidden_information_walk.py` (B): for every component with a form, change what the viewer may not see (other hands, order of decks, others' secret objectives) and keep the public
   counts the same. Form, playability and reason must not change. An effect whose resolution really looks at hidden cards is on a short list with the ruling.
2. `+tests/test_event_moment_walk.py` (A): list the handlers whose text names a phase, step or player and whose registration has no matching condition (`where`, `condition`, `subject`). Fire the event at
   the wrong moment for each and look for a change of state. First the effects that outlive their phase (`Duration.GAME`, `Duration.ROUND`).
3. C: for every central point of `docs/rules/R43.md` 43.1a (payment, trade goods, tokens, exhaust, control, units, technology, points) look for a second calculation in `src/core/`, `src/api/`, `src/engine/` and
   for one in `frontend/src/` that decides what is offered. Compare both on real inputs.
4. D: effects and windows that can be used twice in one resolution (two researches, two productions, two agendas, several planets explored or invaded, repeated cards such as Scuttle).
   Play the second use on facts changed by the first.
5. Every find gets the smallest test that shows it, marked `xfail(strict=True)` with the find's number: A and B in the files above, C and D in `+tests/test_hidden_bugs_found.py`. No test, no find: a suspicion
   that could not be shown goes into its own list.
6. `+docs/audit/hidden_bugs/REPORT.md`: one row for each find - number, kind, component, what the player sees, ruling with line, `file:line`, test, how likely in a real game. Then the suspicions,
   the PAX table, and what was not looked at.

## Done when

- Kinds A and B have a walk that stays in the suite and fails for a new card with the same fault.
- Every row of the report has a strict xfail test that is red for the stated reason, not because of its setup.
- The report says for each kind how much was checked and how much was not.
- No file in `src/` or `frontend/` is changed.
- `## Result` has `### Anti-vacuity`: with the fixes for Lie in Wait and Checks and Balances taken out for a moment, the two walks find them.

## QA

```bash
uv run pytest -q -n auto tests/test_hidden_information_walk.py tests/test_event_moment_walk.py tests/test_hidden_bugs_found.py tests/test_tickets.py
uv run ruff check tests
uv run mypy tests/test_hidden_information_walk.py tests/test_event_moment_walk.py tests/test_hidden_bugs_found.py
```

## Out of scope

- Fixing anything: the director writes the fix tickets from the report.
- Whole games by bots, fuzz and arena runs (rule of 2026-12-23), Playwright.
- Bugs of the look, and the server gaps of T-0884 and T-0895.

## Result

Report: `docs/audit/hidden_bugs/REPORT.md`. New files only; nothing in `src/` or
`frontend/` touched (the T-0906 builder's five files were never edited here -
the anti-vacuity proof below monkeypatches in throwaway scripts under
`C:\Users\Karol\AppData\Local\Temp\opencode\` instead).

Changed files:

- `tests/test_hidden_information_walk.py` (kind B walk: 166 effect forms x 3
  viewers, 710 event-offer forms, playability for all 82 official action cards;
  mutation swaps other hands/secrets/notes at equal public counts and reverses
  every hidden deck order; verified peekers on a short list with rulings).
- `tests/test_event_moment_walk.py` (kind A walk: 21 phase-named event hooks not
  confined by `where`, 7 verified exemptions, 14 fired at the wrong phase).
- `tests/test_hidden_bugs_found.py` (strict xfails: C-1 Corsair capacity official
  NEW; C-2/C-3 Mirror gates - known backlog family, extra gates, not counted;
  D-1 `queue_notes` schedule PAX NEW).
- `docs/audit/hidden_bugs/REPORT.md` (finds tables official/PAX separate, known
  list, suspicions S-1..S-9 incl. the "max steps" reading, question Q-1, honest
  per-kind coverage).

Kinds A and B produced no new find in the walked surfaces (details + uncovered
parts in the report). One new official find (C-1), one new PAX find (D-1).

QA (run once at the end, `-n 4` per orchestrator instruction instead of `-n auto`):

- `uv run pytest -q -n 4 tests/test_hidden_information_walk.py tests/test_event_moment_walk.py tests/test_hidden_bugs_found.py tests/test_tickets.py`
  -> **94 passed, 4 xfailed** in 7.26s.
- `uv run ruff check tests/test_hidden_information_walk.py tests/test_event_moment_walk.py tests/test_hidden_bugs_found.py`
  -> All checks passed.
- `uv run mypy tests/test_hidden_information_walk.py tests/test_event_moment_walk.py tests/test_hidden_bugs_found.py`
  -> Success: no issues found in 3 source files.

Skipped: full suite / Playwright / arena-fuzz - out of scope per ticket and the
2026-12-23 test budget; no other QA was dropped.

### Anti-vacuity

Throwaway scripts in `C:\Users\Karol\AppData\Local\Temp\opencode\`
(`probe_av.py`, `probe_av_b.py`); no `src/` file was edited, not even briefly -
the old behaviour is monkeypatched in-process and restored:

- **B (Lie in Wait shape):** the pre-T-0910 form (both neighbours' hands in the
  play form) patched into the walk's registry copy -> walk fails with
  `action_cards:lieinwait form for p1 reads hidden state`; restored -> green
  (`test_effect_forms_do_not_read_hidden_state[p1]` passed).
- **A (Checks and Balances shape):** `_checks_ready` hook's T-0910 condition
  replaced with `None` (the pre-fix registration) in the in-memory registry ->
  walk fails with `..._checks_ready|event:component.readied:when|... answered
  in phase strategy (text phases: ['agenda']): offers=0 replaced=False
  changed=['active_effects', 'players']`; restored -> green (2 passed).
- The four finds verified with `--runxfail`: each fails at its stated assertion
  (C-1 `assert 1 == 2` on `ship_capacity`; C-2/C-3 `assert False is True` on the
  gates with the central-value control passing; D-1 `assert ['p3'] == ['p3', 'p2']`
  on the queue), then xfails strict in the normal run.

Open questions: Q-1 in the report (intended cost of the Eidolon Maximum where a
cost is read - no ruling found, not guessed).

### Attempt 2

Rework after both reviews (finds stand, walks widened). Still no `src/` or
`frontend/` edits; T-0906 files untouched.

Changed: both walks rebuilt on the shared `tests/hidden_walk_kit.py` (one rich
table builder, lists computed inside fixtures via `rh.ensure_loaded()` /
`rh.all_input_keys()` / `rh.all_hooks()`, canonical set-order-free `ser`).
No silent skips: raising/empty/ungrantable hooks and forms are compared
against explicit expected lists with reasons (`EXPECTED_*` in the kit) - no
floors. B now fills and mutates secret candidates, plot hand/identities,
agenda peeks, relic deck and frontier/stage piles (fields from
`visibility.py`; claimable/revealed left public), asserts public counts equal,
and counts a form checked only when non-empty in some arm with a rich generic
ctx. Real numbers: effect forms 164 keys (156 checked, 8 empty, 0 raising,
0 differing); event-offer hooks 710 (258 checked, 436 empty, 12 raising,
4 legitimately differing peeks named with texts); playability 142 official
cards (base/pok/codex1/thunders_edge, list asserted non-empty); Sabotage
reaction cards covered with the held window open, other 96 reaction cards
named in `EXPECTED_REACTION_NOT_WALKED`. A now fires every wrong phase, grants
and asserts `owned_sources` (leader unlocked, event source set), holds no
agenda state outside the agenda phase, widens the phrase match, lists 14 PAX
candidates as not walked, and names the 5 fired hooks in the report; the
step/player clause arm is stated plainly as not done. C-1 now goes through
`capacity.capacity_report` (state + player); the report lists all 29
flag-dropping `resolve_unit_variant` sites with player-availability and
noticeability, cites `te_breakthroughs.json:196`/`te_units.json:345` for
Capacity 2, adds the `F_mahact.md:18-20` line to D-1, marks reading-only
comparisons as such, and says S-1/S-2 are real frontend errors without tests
because this ticket may not touch `frontend/`.

QA (once, `-n 4`): `uv run pytest -q -n 4
tests/test_hidden_information_walk.py tests/test_event_moment_walk.py
tests/test_hidden_bugs_found.py tests/test_tickets.py` -> **14 passed,
4 xfailed** in 13.58s. `uv run ruff check tests` -> only 2 pre-existing errors
in `tests/test_activity.py:1067,1082` (not this ticket's files; ours clean:
`ruff check` on the 4 files passes). `uv run mypy` on the 3 test files +
`tests/hidden_walk_kit.py` -> Success, no issues.

### Attempt 2 anti-vacuity

Throwaway monkeypatch script `C:\Users\Karol\AppData\Local\Temp\opencode\probe_av3.py`
(in-memory only, no `src/` edits), each case turns a walk red, restored green:

- Made-up form reading a hand (`action_cards:zz_fake_reading` inserted into the
  in-memory input registry): B walk fails - `effect forms reading hidden
  state: ['action_cards:zz_fake_reading (base/p1)', ...]`.
- Made-up form that raises (`zz_fake_raising`): B walk fails - `effect forms
  that raise: {'action_cards:zz_fake_raising': 'raises combat/p1:
  RuntimeError with the generic ctx'}`.
- Made-up hook without a phase condition (Checks-shaped, registered under
  `temporary_hooks`): A walk fails - `..._fake|event:component.readied:when|...
  answered in phase strategy (text phases: ['agenda']): ... changed=['players']`.
  Restored: both walks green.
- C-1 re-verified with `--runxfail`: fails at `assert report.general == 2`
  (`assert 1 == 2`) through `capacity_report`; xfails strict normally.

### Attempt 3

Only the re-review items. Still no `src/`/`frontend/` edits.

1. **Ability forms restored**: `register_ability_inputs` forms walked again
   (`technologies:htp`, `technologies:pa` via `rh.all_abilities()`/
   `ability_for()`, same arms/rules; both checked, 0 diffs); the dead
   `abilities:` branch in `_effect_fn` is gone. Effect universe is now 166
   (asserted).
2. **Toggle-only hooks excluded by structure**: `kit.has_real_inputs_fn`
   recognises condition-toggle-only wrappers (no real inputs fn) - **343
   hooks** leave the walk universe by structure, not by list; its own test
   (`test_inputs_fn_recognition_helper`) pins one hook of each kind plus a
   fake wrapper without an `fn` freevar, failing with a clear message if
   `spend_forms` renames it.
3. **105 real-fn hooks reached harder**: enriched ctx (event/moment keys,
   active-effect ids) plus agenda (step RESOLVED, agenda id from `where`) and
   granted arms: of 367 real-fn hooks, 258 checked, **92 empty, 13 raising**
   (named, true reasons in the kit lists), 4 legit peeks.
4. **Key-set comparisons with fix-it messages** everywhere ("fix the leak,
   give the form a context, or add the key with a reason to <LIST> in
   tests/hidden_walk_kit.py"); PAX A hooks (17) and reaction cards (96) are
   counts only, no key equality (asserted counts).
5. **Hidden fields from visibility itself** (`_PRIVATE_LIST_FIELDS` imported
   in the kit, no hand copy): claimable objectives and revealed secrets are
   now filled and changed too (`project_counts` does not count claimable;
   revealed secrets keep their length - no public count depends on contents,
   stated in the report); agenda peeks really seeded. New test asserts every
   private field is non-empty and differs after mutation.
6. **Walk A**: phrase match widened ("at the start of the next strategy
   phase", multi-word descriptors); clause taken from the hook's own outcome
   (where/source, plus `_law_for`/`_law_against` condition - `_revolution`
   correctly stays on its For clause). New official candidates
   `_arms_against`, `_constitution`, `_rep_against`, `_revolution_against`
   exempted in code with card text + sole caller `agenda_phase.py:1326`;
   official candidates 11, fired 5 (named in report), variant candidates 17.
7. **Official sources from `registry.enabled_sources`**, no tuple in the test.
8. **Report numbers** updated (343/92/13; asserted counts vs hand-counted
   scans marked).
9. **One `walk_registry` fixture** in `tests/hidden_walk_kit.py` shared by
   both walks; dead branch in `catalog_ids` removed.

QA (once): `uv run pytest -q -n 4 tests/test_hidden_information_walk.py
tests/test_event_moment_walk.py tests/test_hidden_bugs_found.py
tests/test_tickets.py` -> **15 passed, 4 xfailed** in 15.65s.
`uv run ruff check` + `uv run mypy` on the 3 test files +
`tests/hidden_walk_kit.py` -> all clean. (Whole-`tests/` ruff still shows the
2 pre-existing `test_activity.py` hits from attempt 2, untouched.)

### Attempt 3 anti-vacuity

Throwaway monkeypatch script `C:\Users\Karol\AppData\Local\Temp\opencode\probe_av4.py`
(in-memory only):

- (1) Ability form patched to read a hand (`technologies:pa` inputs replaced):
  B walk red - `EXPECTED_DIFF_EFFECT_FORMS keys differ
  (extra=['technologies:pa'], ...)`; restored green.
- (5) Mutation patched to skip `claimable_objectives`: red -
  `claimable_objectives unchanged for p2`; restored green.
- (6) `_arms_against` exemption removed in-memory: walk red; plus a fake
  Checks-shaped hook on the Arms Reduction Against clause registered under
  `temporary_hooks` - detected as a candidate with phases `['strategy']`
  (next-strategy regex + outcome clause), walk red; restored green.

### Attempt 4

Last rework, only the six open points; `src/` and `frontend/` not touched. No new find.

Changed: `tests/hidden_walk_kit.py`, `tests/test_hidden_information_walk.py`,
`tests/test_event_moment_walk.py`, `docs/audit/hidden_bugs/REPORT.md`
(`tests/test_hidden_bugs_found.py` unchanged).

1. The exact counts are gone from the tests; key sets and `fired == official - exempt` stay, lists are
   only asserted non-empty. The numbers are a dated snapshot in the report.
2. `grant_source` puts units and planets on the table and unlocks breakthroughs, Keleres and its heroes:
   71 -> 5 hooks without a source (Uncharted Space planets, not in the official registry). Such a hook has
   no granted arm; an official one fails the walk with the reason.
3. `yssaril.so_ata_look` gets `ctx["hand"]` and is an expected peek (`pok.json:882`, `R62.md:331`).
4. Reached and clean: `obsidian_gained` (and its PAX twin), `_give_note`, `legionnaire_place`;
   `_revolution_apply` left the empty list with them. The table now has both home systems, 3 secret
   objectives and a note for p1. Now 263 checked, 88 empty, 11 raising, 5 peeks of 367.
5. Reasons in the lists read "observed: ..."; kit and report say they are not statements about the card.
6. Messages name lists that exist (two empty dicts added, walk A points at `_EXEMPT`); an ability without a
   form is skipped; unused parameter gone; the helper test builds both wrappers itself; report header and
   the 8 hand-counted hooks fixed.

QA (once): the pytest command above with `-n 4` -> **15 passed, 4 xfailed** in 16.41s; `ruff check` and
`mypy` on the four test files -> clean. Skipped: nothing else was asked for.

### Attempt 4 anti-vacuity

In-memory patches in `C:\Users\Karol\AppData\Local\Temp\opencode\t0912_av.py`, no file edited:

- (2) Units refused as in attempt 3: red, `official hooks whose source p1 could not be given:
  {'...bastion.a3_valiance...': 'source kind unit not grantable on the walk table', ...`. A planted hook on
  `unit:bastion_mech` that shows a hand only when the unit is owned: red, `EXPECTED_DIFF_EVENT_HOOKS keys
  differ (extra=['__main__.planted|...'])`; with the granted arm taken away it is not found.
- (3) `so_ata_look` taken off the list: red, `EXPECTED_DIFF_EVENT_HOOKS keys differ (extra=[...so_ata_look...])`;
  `ctx` without the hand: red, `EXPECTED_RAISING_EVENT_HOOKS keys differ`.
- (1, 6) A clean new hook and an ability without a form: both stay green without any list or number.
- All restored: green.
