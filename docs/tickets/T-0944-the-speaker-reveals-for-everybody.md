---
id: T-0944
title: The speaker reveals the new public objective and the whole table sees it turn at the same moment
status: review
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

After the scoring the status phase waits with the new objective face down. The speaker presses "Reveal", the card turns over on every screen at once and everybody sees who revealed it. Then each player reads for as long as they like and closes it for themselves.

## Context

- The user (2026-12-25): "z tym reveal to myślałem, że dla wszystkich widać, jak ktoś kliknie", and yes to the proposal of the orchestrator: face down for all, the speaker clicks, the card turns for all in the same moment, "Continue" only for oneself; a bot as speaker reveals after a short moment, an absent speaker is covered by the bot that takes the seat.
- Rules: `docs/rules_tirules/R_status_phase.md` step 2: "The speaker reveals an unrevealed public objective card by flipping that card faceup". `docs/rules/R41.md`.
- Today `src/core/status_phase.py` `_after_scoring` runs steps 2 to 5 in the commit of the last "Done scoring" (`reveal_next_public`, the deal of action cards, the return of tokens, two new tokens each). `StatusStep` in `src/core/game_state.py` knows SCORE_OBJECTIVES, REDISTRIBUTE and COMPLETE.
- T-0930 has drawn the reveal: the panel stops at step 2 with `ObjectiveReveal` until "Continue", on each screen by itself. That look stays (accepted by the user); this ticket moves the moment of turning to the speaker.
- Who reads the steps: `src/core/actor.py:490`, `src/core/turn_flow.py:218`, `src/core/phase_flow.py:139`, `src/engine/legal.py:673`, `src/api/web_objectives.py:222`, `src/core/hooks/reactions_stop.py:268`, `src/core/hooks/factions/l1z1x.py:1101`, `:1120`, `status_phase.skip...` (`:674`).

## Steps

1. `docs/rules/R41.md`: the step waits for the speaker (source and user decision with date), before the code.
2. `src/core/status_phase.py`, `src/core/game_state.py`: a new status step between the scoring and the tokens. The last "Done scoring" stops there; the speaker is the one who has to act. `reveal(state, player_id)` flips the objective and runs steps 2 to 5 as today, in the same order and with the same events.
   - No objective left, the last round and a winner end the game as today, without waiting for a click.
   - The abilities "at the start of" and "during" the status phase keep their moment.
   - An old save in SCORE_OBJECTIVES or REDISTRIBUTE goes on.
3. `src/api/routers/status.py`: `POST /status/reveal` with `actor: ActorId`, only the speaker (422 for others); classified in the lists of the guards. God-Mode and "Skip phase" get past the step.
4. Bots: a bot as speaker reveals by itself; so does a seat covered by a bot. Between the last "Done scoring" and the reveal of a bot the table sees the face-down card for about 2 s: use the pacing the bots already have, no clock in `core/`. Simulations and arena runs lose no time.
5. Activity and notice: "<speaker> revealed <objective>" as an entry of its own; `src/core/activity.py`, `describeActivity.tsx`, `tests/test_activity.py`.
6. `frontend/src/domains/game-shell/components/StatusPhasePanel/**`: while the step waits, everybody sees the card face down. The speaker has the button "Reveal", the others read "Waiting for <speaker> to reveal". The turning starts when the new state arrives, on every client. After it the panel of T-0930 with "Continue" for oneself. Tutorial texts and "What now?" follow.
   Which objective comes next is hidden: the payload says only the stage. The order of the deck reaches no client.
7. Tests: speaker human, bot, covered in the middle; not the speaker; last scorer is the speaker; no objective left; last round; PAX Minister of Policy and the L1Z1X hooks; undo before and after the reveal; save and load while it waits; a strict projection of the waiting state; an API scenario; vitest for speaker, other player, spectator, reduced motion.

## Done when

- In a game with two browsers the card turns on both when the speaker clicks, and not before.
- No game stops: bot speaker, covered speaker, the speaker who left.
- Nobody can read the next objective before the reveal, in no payload.
- The user accepts it in the running game. `## Result` has `### Anti-vacuity`.

## QA

```bash
uv run pytest -q -n 4 tests/test_status_phase.py tests/test_activity.py tests/test_visibility.py tests/test_actor_guard.py tests/test_bot_seat.py tests/test_seat_takeover.py tests/factions
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/StatusPhasePanel
npx vitest --run src/domains/game-shell/components/StatusPhasePanel src/domains/tutorial src/domains/game-shell/components/ActivityPanel
npm run e2e -- network-game.e2e.ts
```

## Out of scope

- The look of the status phase (T-0941), the reveal of the first two objectives at the start of the game, the reveal of agendas.

## Result

The status phase stops at the new step `REVEAL_OBJECTIVE` after the last "Done scoring". Everybody sees the card face
down; the speaker presses "Reveal" (`POST /status/reveal`) and steps 2 to 5 run in that commit as before. The card
turns when the new state arrives, on every client; the look and "Continue" for oneself are those of T-0930.

- Rules: `docs/rules/R41.md` (source, user decision), `docs/rules/R65.md` (pause of a bot speaker).
- Core: `src/core/{status_phase,game_state,actor,phase_flow,activity}.py`. `turn_flow.py`, `reactions_stop.py` and
  `l1z1x.py` needed no change: they already ask for `COMPLETE` / `REDISTRIBUTE`.
- API and bot: `src/api/routers/status.py`, `src/api/web_objectives.py` (`revealStage`: only the stage),
  `src/api/{bot_http,bot_runner}.py`, `src/engine/{actions,legal}.py`.
- Frontend: `StatusPhasePanel/**`, the sentence `objective.reveal` in `describeActivity.tsx`, `useBoardEditor.ts`,
  `types.ts`, `activity.gen.ts` (generated), `GameScreen/names.ts`, tutorial texts, `e2e/audit/windows.audit.ts`
  (list of steps).
- Not in the queue row but needed by the steps: `bot_http.py`, `bot_runner.py` (step 4), `R65.md`, `useBoardEditor.ts`,
  `types.ts`, `names.ts`, `frontend/src/domains/tutorial/**` (step 6), `windows.audit.ts`.

Behaviour of the edge cases:

- Bot speaker, and a bot that covers the speaker in the middle: two ordinary bot pauses, measured 2.2 s in the preview.
  Simulations and the arena have no pause, only one more move with a single option.
- Step 2 begins when scoring ends, so effects "after the Score Objectives step" (PAX Support for the Throne) keep their
  moment and a victory from them does not wait for a click. Last round / no objective left: the game ends as before.
- Saves: a save that waits for the reveal goes on; an old save in `SCORE_OBJECTIVES` or `REDISTRIBUTE` too, also one that
  waits for the deal of Minister of Policy. "Skip phase" passes the step and that deal (it was a 422 there before).
- `visibility.py` needed nothing: the strict projection already hides both objective decks.

### QA

- `uv run pytest -q -n 2` on the ticket's list plus `test_status_api`, `test_player_undo`, `test_wait_reasons`,
  `test_timing_emissions`, `test_settle_label_classification`, `test_activity_contract`, `test_frontend_contracts_sync`,
  `test_tickets`, `test_rulings_politics`: 3215 passed.
- Run once before that, green: `test_technologies_general`, `test_rulings_objectives`, `_objectives_2`,
  `_ac_eco_planets`, `_ac_agenda_riders`, `test_action_card_windows`, `test_pax_agendas_2`.
- `uv run ruff check src tests`, `uv run mypy src tests`: clean. `tsc`: clean. `eslint` on the changed folders: clean.
- `npx vitest --run` StatusPhasePanel, tutorial, ActivityPanel: 619 passed.
- Preview over HTTP with two seats: another player gets 422, both seats keep the card face down until the speaker
  reveals, then both have it. Then watched in browsers, see `### Watched in two browsers`.
- `uv run pytest -q -n 2 tests/engine/test_legal_windows.py tests/engine/test_passive_games.py`: 55 passed.
- After the fixes of the watch: `tsc`, `eslint` clean; vitest StatusPhasePanel, tutorial, ActivityPanel, `windowSlots`,
  `cardZoneLayering`, `strategy/cards`, `layouts`: 693 passed.

Skipped: Playwright (`network-game.e2e.ts`), build and the full suites (instruction of the orchestrator).

### Anti-vacuity

Each hunk was disabled by hand, the tests failed, the hunk was restored and the tests ran green (QA above).

- The wait (objective revealed at once): `test_the_reveal_waits_for_the_speaker` `assert ObjectivesSta... == ObjectivesSta...`.
- Skip past the deal: `test_skip_phase_gets_past_the_reveal_and_the_deal_of_minister_policy` and
  `test_an_old_save_waiting_for_the_action_card_deal_goes_on` "Wrong status step (now: ..., expected: COMPLETE)".
- Double pause of a bot: `test_a_bot_in_the_speakers_seat_reveals_after_a_moment` (bot, covered) `[1.0] == [2.0]`.
- Activity: `test_the_reveal_of_the_speaker_is_an_entry_of_its_own` `('update', 'p2', None) == ('objective.reveal', ...)`.
- Payload: `test_only_the_stage_of_the_waiting_objective_is_known`, `test_the_speaker_reveals_for_the_whole_table`
  `('REVEAL_OBJECTIVE', None) == ('REVEAL_OBJECTIVE', 1)`.
- Move of the bot: `test_a_bot_speaker_has_one_move_and_the_others_wait` `{'p2': []} != {'p2': ['status_reveal']}`.
- Wait reason: `test_status_scoring_and_redistribution` `[('p2', 'VACUITY')] == [('p2', 'reveal')]`.
- Moment of step 2: `test_step_two_begins_when_scoring_ends_not_with_the_reveal` `['score_objectives'] == [..., ...]`.
- The speaker becomes the active player: `test_undo_before_and_after_the_reveal_of_the_objective`
  `None == 'The turn has passed to another player'`.
- Panel (face-down block off): 5 tests of `StatusPhasePanel.test.tsx`, e.g. `Unable to find ... "Hidden objective"`.

### Watched in two browsers

Headless Chromium, 2560x1440, A = speaker, B = other player, C opened after the reveal; shots in
`frontend/test-results/T-0944/` (untracked). No spec was added.

- Face down in both; B reads "Waiting for The Clan of Saar to reveal" and has no button. Everything B received up to the
  click (61 messages: 5 web-data, 4 socket): the objective is only in `variant-data`, which equals the public PAX
  catalogue the server gives without a game, so it does not say what was drawn.
- After the click the card turns in both, from its first frame (0 ms, back side) to the end (1650 ms), with the right
  front. The server's signal reached A and B in the same millisecond. The first drawn frames were 157 to 721 ms apart
  in six runs with a human speaker and 28 ms with the bot speaker. Each client loads and draws for itself; both
  browsers and the server shared one machine. There is no common start time.
- "Continue" in B left A and C alone, in A left C alone. C sees the open card.
- Bot speaker: face down for about 2 s, then it turns in both.

Found and fixed in `StatusPhasePanel`:

1. The card jumped sideways when it began to turn (the column beside it changed its width). Now x is the same in all frames.
2. In the middle of the turn the corners were cut by the panel. A flatter perspective, only in this panel: at least
   11 px of room in every frame. This changes the turn of T-0930 slightly.
3. A page opened after the reveal showed the OFFICIAL text of a PAX card (the PAX texts arrive later and nothing drew the
   panel again). The card now stays face down until they are here. The same read makes the scoring list show the PAX texts.
   Anti-vacuity: "a page opened after the reveal waits for the PAX texts before it turns the card" fails without it
   (`Unable to find ... "Hidden objective"`), green with it. 1 and 2 are CSS, measured in the browser, without a test.

### Accepted, and two corrections after it

The user accepted it on 2026-12-25 ("akceptuję wszystko"). Then, from the orchestrator's look at the shots:

1. **The name waits for the front of the card.** New `frontend/src/state/revealScreen.ts`: the status panel says when its
   card lies face down or turns, and lets go when the animation ends. Until then `useActivityFeed` ends before the reveal,
   and the shared game data (`GameContextProvider`) shows the objective still face down, also in the point tracks. So
   Activity, the log, notices, the tables below the map, the hand and the search need no change of their own, and
   **nothing is needed in `ActivityPanel/**` or `GameScreen/Log*` of T-0909**.
   - It lets go at once with reduced motion, a hidden panel, "Continue" in the middle of the turn, an unmounted panel or a
     cancelled animation, and after 3 s in any case. A screen without the panel never holds anything.
   - Everything after the reveal waits with it (at most 3 s), so no reader takes later entries for seen and skips it.
   - A page opened after the reveal leaves out only that one line, or old entries would come back as news.
2. **The guide and "What now?" follow this screen.** While the card is open they say "Read the new public objective, then
   press Continue", also when the table has already moved on; after Continue they give the step of the table.
3. **Singular and plural in `describeActivity.tsx`** (list of the designer in T-0909): cards of a hand, trade goods,
   commodities, votes, "gained 1 ..." and counted units ("2 Destroyers", as the headlines already had it). No facts changed.
   Left as they are, because they are not about number: "resolved Freelancers (3) - Declined.", "+1 Infantry" beside
   Liberate, "gained Lodor" under "established control", "- drawn", "discarded Uprising" for a played card.

QA: vitest `src/state`, tutorial, StatusPhasePanel, ActivityPanel: 724 passed; Notifications, GameScreen, chronicle ran with
ActivityPanel (517 of 518, the one failure was a wrong expectation in the new test, corrected). `tsc`, `eslint` clean.
**Not looked at in a browser**: the end of the turn is simulated in the tests (jsdom has no animations). Preview stopped.

Anti-vacuity, each hunk off, then restored and green:

- feed: `[3, 7, 8, 9]` instead of `[3, 7]`; late page: `[3, 7]` instead of `[3, 7, 9]`; tables: no `UNREVEALED`.
- letting go (no animation, end or cancel, time limit, unmount): `{ round: 2, ... }` instead of `null`; an old turn after an
  Undo: `null` instead of `{ round: 2, late: false }`; the panel says nothing: `held: null`.
- guide and coach: no "then press Continue", guide step `undefined`, hint "Status phase".
- wording: `lost 1 action cards`, `Red gained 1 trade goods`, `-2 Cruiser`, `cast 1 votes`, `+1 trade goods`, `+1 commodities`.

### The case for `Notifications/notices.ts` (T-0909 has the file)

In `headlineNews`, beside `explore.draw`:

```ts
case "objective.reveal":
  return { card: a.subject ? { kind: "objective", id: a.subject } : null };
```

- Nothing else is needed: the sentence comes from `describeActivity`, `NamedKind` and `hintFor` know `objective`.
- The line `own.has(a.actor_id)` above it gives the speaker no notice of their own reveal, like every other own move.
- Test for `notices.test.ts`: an entry `{ kind: "scoring", action: "objective.reveal", actor_id: "p2", subject: "corner",
  facts: [{ type: "objective_revealed", value: "corner" }] }` gives one notice with the card `corner`; none when `p2` is own.
- The notice does not spoil the turn: it reads the same feed, which waits for the front (see below).

### After the merge

- `Notifications/notices.ts` has the case `objective.reveal` described above, with its test in `notices.test.ts`: one notice
  with the card, none while the feed is held for the turn, none for the speaker.
- The seams with T-0909, T-0932, T-0948 and T-0949 (Log/Named, marks on the map, R65, `test_seat_takeover.py`) needed no fix.
- QA: `tsc`, `eslint` clean; vitest Notifications, ActivityPanel, GameScreen, `src/state`, `map/components/layers`: 788 passed;
  `uv run pytest -q tests/test_seat_takeover.py tests/test_tickets.py`: 48 passed. Not looked at in a browser.
- Anti-vacuity: without the case "the speaker's reveal names the objective once, after the card has turned on this screen"
  fails (`Cannot read properties of undefined (reading 'parts')`, no notice); restored, green.

### After the shared run

`tests/engine/test_fuzz_seats.py::test_without_seats_keeps_todays_moves` pinned 101 steps and got 102. Cause: the reveal of
the speaker is a move of its own. Proof from the step logs of `main` and of this branch:

- Moves 0-97 are identical. Move 98 is the one added move, `{"kind": "status_reveal", "player_id": "p3"}`, right after the
  last `status_finish_scoring`.
- The three `status_redistribute` after it are there in both logs, with other numbers and in another order: the added move also
  draws from the random generators of the fuzzer. With these put back after the reveal, the log without move 98 is
  exactly the old one (same 101 lines).

The pin is moved to 102 steps and the new hash, with a comment. Only the test changed.

Anti-vacuity: the code of `main`, without the reveal, gives 101 steps and the old hash `11b3a7a3...`; this branch gives 102 and
`f20eefeb...`. The old pin fails on this branch (`assert 102 == 101`), the new one is green.

### Open for the orchestrator

1. Backlog (older than this ticket): while PAX Minister of Policy deals the action cards, no deck has changed yet, so the
   speaker can take the reveal back after everybody has seen the card. Fix: `hold_rewind._revealed_between` also returns
   true when `prev.objectives.revealed != nxt.objectives.revealed`.
2. Seen on the way, not touched: the objectives table below the map showed official texts in this PAX game ("Build
   Defenses: Have 4 or more structures") on a freshly opened page. It looks like the same cause as fix 3.
