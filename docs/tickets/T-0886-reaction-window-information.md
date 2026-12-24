---
id: T-0886
title: Reaction windows say what happened, what you can play and what follows if you pass
status: done
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

The player reads one window and knows enough to decide: who did what and where, which cards fit and what they say, what happens
after a pass, and what led to this moment. When the window closes, a short notice says how it ended.

## Context

- Spec: `docs/plans/reaction-windows.md` section 2. User decision 2026-12-23. After T-0885 (same files).
- The windows: the protective pause (`src/core/reaction_pause.py`) and the Sabotage hold (`src/core/card_hold.py`).
- Backend today: `_reaction_pause` (`src/api/web_game.py:306`) sends a general label ("After the combat roll") and one player. System, planet, units and hits are
  known only to `OpenWindow.ctx` and are dropped when `reaction_pause.sync` builds the `ReactionPause`. `_held_play` (`web_game.py:366`) already
  sends the name and text of the held card.
- Frontend today: `BottomHandDock/{ReactionPauseBanner,HeldPlayBanner}.tsx`. Cards you can play come as names only
  (`reactionPlayables.ts`); `ActivityPanel/RecentActivity.tsx` is folded, shows 5 entries and does not leave out passes; nothing is shown after the close.
- **Privacy.** The event facts are public ones: check each against what the same player sees on the board. The list of playable cards comes from the viewer's own hand
  and never appears in the payload of another player or a spectator. The result names a pass exactly like the Activity entry does today:
  `reaction_window.record_pause_passed:356` explains why membership and order must not come from `passed`.
- Texts are English, short, without icons (T-0876 follows). Card texts come from the catalogue, never typed by hand.
- `src/core/game_state.py`: new fields need defaults, old saves load.

## Steps

1. `src/core/game_state.py`, `src/core/reaction_pause.py`, `src/core/card_hold.py`: the window keeps public facts of its event as data, not as a sentence: actor, target
   player, system, planet, units, number of hits, card or component. One function builds them from `OpenWindow`; a point without extra facts keeps its label.
2. `src/api/web_game.py`, `src/core/visibility.py`, `frontend/src/entities/data/types.ts`: the facts in the view.
3. `+frontend/src/domains/game-shell/components/BottomHandDock/windowStory.ts` (with a test): facts to a sentence, for example "Letnev sustained damage on a
   Dreadnought in Mecatol Rex", and the line "If you pass: ..." for every window kind.
4. Both banners: the sentence, the playable cards with name and full text, the "If you pass" line, and the last 3 important events, all visible without a click.
   `RecentActivity` gets a variant for this; passes and technical entries are left out by `activityFilter.ts`.
5. A notice of about 4 s after the close, which blocks nothing: what was played, or that nobody reacted. Reuse the existing notice (`appStore.setNotice`) if it fits.
6. Tests: one per window kind that the facts are there; third player and spectator; the sentence for every kind; the notice.

## Done when

- Every kind in `reaction_pause.PAUSE_POINTS`, and Sabotage, has a sentence with who, what and where, and an "If you pass" line. A guard test lists the kinds and fails
  when a new one has no text.
- A sustain window names the ship, the system and the hits left; a combat roll names both sides and their hits.
- The payload of another player or spectator does not contain the names of the cards you can play; a test compares two states that differ only in hands.
- Nothing in the window needs a click to be read at 1920x1080, except a card text longer than the window, which scrolls.
- The notice disappears by itself and takes no clicks away from the board.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_card_hold.py tests/test_web_data.py tests/test_visibility.py tests/test_activity.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell
npx vitest --run src/domains/game-shell src/domains/offers
```

## Out of scope

- Window timing (T-0885). The look: T-0877 arranges this content together with the hand.
- Decision windows that are not reactions; the Activity panel itself.

## Result

Window information (spec `docs/plans/reaction-windows.md` section 2): every reaction window now says who did what and where, which of the viewer's cards fit (name + full catalogue text), what follows a pass, shows the last 3 important events without a click, and announces how it ended via the existing notice.

**Backend restart needed** (new `facts`/`lastWindowResult` payload fields and `GameState` fields; old saves load via defaults).

Changed files:

- `src/core/game_state.py`: `WindowFacts` and `WindowResult` models; `facts` on `ReactionPause`/`HeldPlay`; `window_result`/`window_result_seq` on `GameState` (all defaulted, old saves load).
- `src/core/reaction_pause.py`: one whitelist builder `window_facts(state, window)` (player ids must be seated, systems on the board; fills attacker/defender/pending hits and sustained-ship counts from public combat/invasion state); wired into `sync`. `_record_result` at the pause close sites in this file (sync passed-window and immediate-settle, `answer_pause`, `try_release`).
- `src/core/card_hold.py`: held-play facts in `begin` (`_held_facts`: actor = card player, card = played card, window facts rebuilt by the one builder when a reaction window is attached, system/planet/target from the played card's public params); `_record_hold_result` in `resolve`/`cancel_in_place` (cancelled vs resolved, counter player for a resolved Sabotage). Appended tests only in `tests/test_card_hold.py`.
- `src/api/web_game.py`: `facts` in `reactionPause`/`heldPlay`, `moment` in `reactionPause`, new `lastWindowResult`. `src/core/visibility.py`: no change needed - beside the existing pass redaction, facts/result carry only public post-close data (verified by the privacy tests).
- `frontend/src/entities/data/types.ts`: `WindowFactsData`, `WindowResultData`, `facts` fields, `lastWindowResult`, optional `moment`.
- `+frontend/src/domains/game-shell/components/BottomHandDock/windowStory.ts` (+ test): facts to a sentence and the "If you pass: ..." line for all 28 pause points + Sabotage (`WINDOW_KINDS`), plus `windowResultNotice`. Texts are English prose from facts/catalogue lookups - no icons or arrows.
- `ReactionPauseBanner.tsx` / `HeldPlayBanner.tsx`: story line, pass line, own playable cards with full text (list), `RecentActivity variant="important" limit={3}`, a seq-guarded close-notice effect (first sight after mount/reload only records the seq; StrictMode-safe, fires once per result via `appStore.setNotice`, whose panel auto-dismisses and cleans its timers).
- `reactionPlayables.ts`: rows carry catalogue `text` (`textOfCard`/`textOfNote` resolvers; components already had it).
- `BottomHandDock.tsx` (shared file, minimal hunk): 2 lines passing `textOfCard`/`textOfNote` (same lookups as the existing name resolvers).
- `ActivityPanel/RecentActivity.tsx`: `variant="important"` (always open, no toggle); `activityFilter.ts`: `isImportantActivityEntry` (drops God Mode, `reactions.passed/quick/wait/window`, any `.pass` action and grouped `reactions_passed` facts).
- Neighbour test adaptation: `ReactionBannerShell.test.tsx` (mocks the new feed/context hooks; toggle assertions now assert the single always-open list).

QA (targeted, per test budget; no Playwright):

- `uv run pytest -q tests/test_reaction_pause.py tests/test_card_hold.py tests/test_web_data.py tests/test_visibility.py tests/test_activity.py` -> 387 passed.
- `uv run ruff check src tests` -> all checks passed (a transient run showed 2 unused-import errors in `src/engine/legal.py` / another suite - parallel T-0887/T-0894 work in this tree; not mine, not touched, and clean on re-run).
- `uv run mypy src tests` -> success, no issues (901 files).
- `npx tsc --noEmit -p tsconfig.app.json` -> clean. `npx eslint src/domains/game-shell` -> clean.
- `npx vitest --run src/domains/game-shell src/domains/offers` -> 155 files, 1135 tests passed.

Skipped: Playwright (test budget), full pytest suite, 1920x1080 visual check (layout belongs to T-0877; content is always visible, only a long playable-card text can grow the banner list).

Privacy: facts are built by whitelist from public window context + public board state; playable-card texts are built client-side from the viewer's own playability inputs only. Tests compare payloads of two states differing only in hands (other player and spectator, pause and hold) - identical, no playable card names.

### Anti-vacuity

- Backend: with `facts=` removed from the `ReactionPause` construction and `_record_result` emptied (edit-tool revert in `reaction_pause.py` only), `test_fakty_okna_agendy_niosa_mowce_i_agende`, `test_fakty_po_rzucie_walki_obie_strony_i_trafienia` and `test_wynik_zamkniecia_pauzy_jest_publiczny_i_bez_kart` FAILED (e.g. `assert result is not None`); restored -> 9 passed.
- Frontend: with five temporary reverts (sustain hits-left dropped in `windowStory.ts`, `isImportantActivityEntry` forced true, the `important` branch disabled in `RecentActivity.tsx`, the sabotage `setNotice` call removed, playable row `text` emptied), 7 new tests FAILED (`windowStory` sustain, both `activityFilter` cases, `RecentActivity` important variant, both `HeldPlayBanner` cases, `reactionPlayables` catalogue texts); restored -> all green (100 tests in the touched banner/feed suites).

Open questions: none. Note: a pause closed through `reaction_window.settle_answered` (preference changes) does not record a result - that module is outside this ticket's files, and the feed still records the pass; the notice is best-effort at close sites owned here.

### Attempt 2

Both reviews' CHANGES_REQUESTED points 1-15 fixed. Backend restart still needed.

1. Sustain `hits_left` now reads the hits the actor really still has to assign: combat `pending_hits[actor]`, or outside combat `space_cannon.pending_hits(state)` when its target is the actor; unknown leaves the part out. Test distinguishes pending (2) from sustained count (3) and the unknown case.
2. The `settles_now` branch in `sync` records NO result (a window nobody saw); solo no longer gets a notice per step, and it cannot overwrite a real close. Test with a solo all-auto-passed sync.
3. `queued_plays.resolve_next` amends the just-closed pause's result (matched by `window_key`) only on a successful resolution - in the same commit, before publish. A play returned unplayed never reaches the amendment, so it stays indistinguishable from a pass (54.17). Tests: resolved queued card is named; returned-vs-pass result payloads are equal for other players and a spectator.
4. Client guard rewritten in the shared `useWindowCloseNotice`: mounting with no result then fires for the first close; a result present at mount stays silent; a lower seq or null resets silently, only a higher seq fires (Undo/Hold-rewind safe). The two silent-first-result banner tests were rewritten accordingly.
5. One shared writer `reaction_window.record_window_result` for ALL close sites, including `settle_answered` (now records); pause sites in `reaction_pause.py` and hold sites in `card_hold.py` call it.
6. Ordinary Sabotage names its canceller: `hooks/reactions_sabotage._cancel` passes the player into `cancel_in_place`. One close = one seq step (the counter `resolve` records only if the Sabotage effect did not). Tests for both the ordinary and counter paths.
7. Counter pass line: "If you pass: Sabotage cancels the card unless somebody cancels the Sabotage." (`windowPassLine(kind, counter)`, used when a counter waits.)
8. Planet facts are catalogue names resolved backend-side (`reaction_pause.planet_name`, registry passed by `sync`/`card_hold.begin`); the model comment says so; the frontend prints planet+system once when they coincide (Mecatol Rex). Promissory note texts go through `resolvePromissoryNoteText` in `BottomHandDock` (no raw `<color>`).
9. Every pass line audited against what the engine does after the close; fixed false ones (`phase/end` -> the phase ends, `phase/start` -> the phase starts, sustain -> hit assignment continues, ships moved -> the tactical action continues, combat start/round/end wordings, rolls stand, hit assignment continues after roll windows).
10. `isImportantActivityEntry` drops only entries whose own action is a pass/technical; a real event carrying `reactions_passed` facts stays, and `RecentActivity` strips just those facts at render so no pass line shows. Tests at filter and render level.
11. Guard is no longer vacuous: `WINDOW_KINDS` deleted; the Python guard parses the real STORIES and PASS_LINES table keys and the frontend test iterates the exported tables (keys equal, every entry producing text).
12. Info notices dismiss after ~4 s (`PhaseNoticePanel.INFO_DISMISS_MS`); error notices keep 6 s. New `PhaseNoticePanel.test.tsx` pins both timers. The panel keeps `pointer-events: none` on its wrap, so it takes no board clicks.
13. One shared version: `useWindowStoryResolvers`, `useWindowCloseNotice` (in `windowStory.ts`) and `PlayableTexts` (in `reactionWindowParts.tsx`) serve both banners; per-banner copies deleted. Real `<StrictMode>` test asserts `setNotice` fires exactly once.
14. Texts: "1 hit" grammar everywhere; missing actor falls back to "A player" (no leading space); pause notice says "made a play" (card, note or component); `unit.ability_used/when` names the actor; the Sabotage story names the announced target/where instead of repeating the heading.
15. `facts.target` stays (announced targets are public before Sabotage, C_action_cards) and now shows in the Sabotage story ("Played on Hacan in ..."). A technology to be researched never enters facts (technology named only in the after-research window; held-play params ignore it) - tested on both the builder and `card_hold.begin`.

Also newly touched (named per instructions): `src/core/reaction_window.py` and `src/core/queued_plays.py` (points 3/5), `src/core/hooks/reactions_sabotage.py` (point 6), `reactionWindowParts.tsx` + `PhaseNoticePanel.tsx` (+ its new test) (points 12/13). `BottomHandDock.tsx` was re-read before the hunk; T-0894's sound lines near it were left alone - my hunk is the note-text resolver only.

QA (attempt 2, targeted per test budget; no Playwright, no full suite):

- `uv run pytest -q tests/test_reaction_pause.py tests/test_card_hold.py tests/test_web_data.py tests/test_visibility.py tests/test_activity.py` -> 394 passed.
- `uv run ruff check src tests` -> all checks passed (an earlier run showed 2 engine errors from the parallel T-0887 tree; that builder fixed them, none in my files - noted, not touched).
- `uv run mypy src tests` -> success (902 files). `npx tsc --noEmit -p tsconfig.app.json` -> clean. `npx eslint src/domains/game-shell` -> clean.
- `npx vitest --run src/domains/game-shell src/domains/offers` -> 156 files, 1149 tests passed.

### Anti-vacuity (attempt 2, points 1-7 and 10)

Temporary edit-tool reverts in my own files, tests run red, then restored and re-run green:

- Point 1 (sustain pending hits): reverted to counting sustained ships -> `test_fakty_sustain_nazwa_statek_system` FAILED (3 != 2).
- Point 2 (unseen window): re-added the result in the `sync` settles-now branch -> `test_sync_osobno_zamknieta_pauza_bez_wyniku` FAILED.
- Point 3 (queued amendment): removed the `resolve_next` amendment -> `test_zakolejkowana_rozwiazana_karta_jest_w_wyniku` FAILED.
- Point 5 (settle_answered): removed its record call -> `test_settle_answered_zapisuje_wynik` FAILED.
- Point 6 (canceller + one seq): dropped the canceller argument in `reactions_sabotage._cancel` -> `test_wynik_okna_sabotage_rozwiazana_i_anulowana` FAILED (`played_by` empty); forced the counter `resolve` to always record -> `test_counter_resolve_jeden_krok_seq_i_nazwa_kanclerza` FAILED (`assert (2 == 1)` on seq).
- Point 10 (important filter): restored the grouped-facts drop in `isImportantActivityEntry` -> both new tests FAILED (filter case and the `RecentActivity` grouped-facts render case).
- Restored: backend selection 11 passed; frontend targeted suites and the full QA above green. No TEMP markers remain.

### Attempt 3

Last normal round: points 1-11 fixed. Backend restart still needed.

1. `CouncilMessages.test.tsx` red tests: the mock was wrong, not the app - real `tilePositions` is always `string[]` (`PlayerDataResponse.tilePositions`, backend sends a list), but the mock ignored react-query's `select`, so `useActivityContext` received the whole web-data object. The mock now applies `select`; the harness `webData` gained `tilePositions: []` and its feed mock gained `entries`/`current_seq` (the always-open important list now mounts in those tests). All 5 tests pass.
2. A hold that opens and settles inside `card_hold.begin` (solo, nobody can answer) records NO result - `settle_answered(..., record_hold=False)` on that path only, mirroring the `sync` settles-now rule. A hold that was really open and closes later through `settle_answered` still records. Both tested.
3. `combat.hits_assigned/before` outside combat: the builder takes assignee and count from the public pending hits - `space_cannon.pending_hits(state)` for Offense, `invasion.defense_pending[planet]` for Defense - so the story names the target with its real hits. The frontend never defaults a count: unknown hits (roll-after sides, hits-assigned, sustain left of 0/null) leave the count out entirely. Tested (defense: attacker + 3).
4. `_held_facts` no longer copies raw client params: planet only when it is a registered input of the played card AND a known catalogue id; target/system only when the card has that input (checked against `rules_hooks.inputs_for` keys); the event window's target is never shown as the played card's target. Tested both ways (Direct Hit-style `planet="trust me"` rejected; Diplomacy Rider `position` accepted).
5. Sabotage story restored to the full sentence: who played which card, on whom, where ("Letnev played Direct Hit on Hacan in Mecatol Rex.").
6. `isImportantActivityEntry` keeps a pass entry when facts remain after stripping `reactions_passed` (e.g. a `queued_played` fact); `RecentActivity` suppresses the pass headline for such kept entries so only the play shows. Tests at filter and render level.
7. `cancel_by_component(state, canceller)` names Instinct Training (both variants) and Watcher as the canceller in the result.
8. Only the window-result notice gets ~4 s and click-through: the store's notice gained an optional `ttlMs` (the window hook passes 4000); plain info notices keep 6 s. For a ttlMs notice the panel box is `pointer-events: none` (map clicks pass) with only the close button clickable. Tests pin all three behaviors.
9. `test_fakty_hold_tylko_z_instrumentow_karty` now asserts the to-be-researched technology (and the bogus planet) appear nowhere in the serialised facts.
10. Texts: `combat.round/start` pass line "the combat round goes on"; `combat.roll/before` story uses the facts kind (Anti-Fighter Barrage window named as such); `combat.hits_assigned/before` pass line "the hits are assigned next".
11. `windowKey` removed from the web payload and the TS type (server-only field stays on the model for the queued amendment); stale `hits_left` comments fixed in `game_state.py` and `reaction_pause.py`; `_player_id` dropped in `reactions_sabotage._cancel` (now used).

Also touched: `src/state/appStore.ts` (notice `ttlMs`), `src/domains/agenda/agendaOverlayHarness.tsx` (mock shapes, point 1). `BottomHandDock.tsx` sound lines of T-0894 untouched.

QA (attempt 3, targeted per instructions; no Playwright, no full suite):

- `uv run pytest -q tests/test_reaction_pause.py tests/test_card_hold.py tests/test_web_data.py tests/test_visibility.py tests/test_activity.py tests/factions/test_xxcha.py tests/factions/test_rulings_xxcha.py tests/factions/test_flows_xxcha.py tests/factions/test_flows_empyrean.py tests/factions/test_empyrean.py` -> 527 passed.
- `uv run ruff check <touched py files>` -> all checks passed. `uv run mypy <touched py files>` -> success (full `src tests` was green in attempt 2; touched-file scope per this round's QA).
- `npx tsc --noEmit -p tsconfig.app.json` -> clean. `npx eslint <changed files>` -> clean.
- `npx vitest --run src/domains/game-shell src/domains/agenda src/domains/offers` -> 165 files, 1244 tests passed.

### Anti-vacuity (attempt 3, points 2-6)

Temporary edit-tool reverts in my own files, tests run red, then restored and re-run green:

- Point 2: dropped `record_hold=False` in `begin` -> `test_solo_hold_w_te_samej_kroku_bez_wyniku` FAILED (spurious `WindowResult(kind='sabotage', cancelled=False, seq=1)`).
- Point 3: disabled the outside-combat hits-assigned branch in `window_facts` -> `test_fakty_trafienia_poza_walka_obrona_nalezy_do_celu` FAILED.
- Point 4: made `param_planet`/`param_target` return raw params -> `test_fakty_hold_tylko_z_instrumentow_karty` FAILED.
- Point 5: reverted the sabotage story to "Waiting for a response..." -> `the sabotage story says who played which card, on whom and where` FAILED.
- Point 6: restored the hard drop of pass entries -> the queued-play filter test and the `RecentActivity` render test FAILED.
- Restored: 5 backend tests green, frontend targeted suites green, full QA above green. No TEMP markers remain.

### Attempt 4 (Opus)

Small targeted round. Backend restart still needed.

1. `card_hold._card_input_keys` now returns the names a card really sends: for a `merge` choice the keys of its option values (`position`, `player`, `owner`, `planet`), never the choice's own key. `_held_facts` takes a place only from the board, a planet only from the catalogue and a player only when seated and not the one playing; any other text is dropped. Two faults found on the way and fixed there:
   - The board is `board_graph.board_positions`, not `state.systems`: a system gets a state entry only once something happens in it, so Signal Jamming on an untouched system lost its place.
   - The card's own system now wins over the window's (In The Silence Of Space names any system, the window named the activated one).
   - Inputs read after the card left the hand: compared before / after for every card, all equal. No action card's inputs read its owner's action card hand (only Spy and Lie in Wait read hands, and those are other players').
   - The guard test walks all registered action cards with inputs, official and PAX. Cards that show no chosen place or player (the window's own system still shows for reaction cards), listed with reasons in `_NOT_SHOWN`:
     - No place or player among the choices: `arch_expedition`, `bribery`, `courageous`, `dh1-4`, `divert_funding`, `f_researched`, `fire_team`, `imp_rider`, `impersonation`, `investments`, `lead_rider`, `lieinwait`, `overrule`, `plagiarize`, `politic_rider`, `repeal`, `reveal_prototype`, `sanction`, `sh1-4`, `strategize1-4`, `summit`, `tech_rider`, `trade_rider`; PAX `abs`, `bribery`, `dh1-4`, `hack`, `overrule`.
     - Only the unit's source: `rescue`, `upgrade`.
     - Several places at once (the facts hold one): `f_conscription`, `refit`, `scuttle`; PAX `lucky` (one packed target per die).
     - A place under another key: `s_retreat1-4` (`destination`), `ghost_squad` (`to_planet`, PAX `infantry_planet`), `experimental` (`dock`, position and zone in one text).
   - Shown in part: Exchange Program names the other player, not the two planets. A player who picks themselves is not named as a target.
2. Space Cannon Offense hits: tested through the real engine window (the player hit, 2 hits, the system). With neutral ships as the target the text used to name the shooter; it now names the speaker, who assigns those hits (R_neutral_units notes/10.1), and nobody when there is no speaker. If the speaker is the shooter, the shooter is named, which is what the rule says.
3. `/history` shows a pass without the player (T-0885). `test_queued_plays.py` (3 places) now checks both the public label and the server's own commit label, so "a queued play looks exactly like a pass" is still proven. The search found one more: `test_api_double_submit.py` (`move_label`), fixed. The faction and engine tests do not read public pass labels.
4. `combat.roll/before` pass line names the Anti-Fighter Barrage roll like its story (`windowPassLine` takes the facts); the `hits_left` comment and the `record_result=False` docstring match the code.

Changed files: `src/core/card_hold.py`, `src/core/reaction_pause.py`, `windowStory.ts` (+ test), `ReactionPauseBanner.tsx` (one argument), `tests/test_card_hold.py`, `tests/test_reaction_pause.py`, `tests/test_queued_plays.py`, `tests/test_api_double_submit.py`.

QA (attempt 4):

- `uv run pytest -q -n 4` on `test_reaction_pause`, `test_card_hold`, `test_queued_plays`, `test_visibility`, `test_activity`, `test_settle_label_classification`, `test_reaction_window`, `test_hold_rewind`, `test_player_undo`, `test_api_double_submit` -> 491 passed.
- The other root tests that read `/history` (`test_api`, `test_http_audit`, `test_move_batch`, `test_network_game`, `test_transaction`, `test_transaction_agenda`, `test_tables`) and `test_web_data`: passed in the run before the `test_api_double_submit.py` fix, whose only failure was that file (801 passed, 1 failed).
- `ruff` and `mypy` on the 6 touched Python files -> clean. `tsc` and `eslint` on the 3 touched frontend files -> clean. `npx vitest --run src/domains/game-shell/components/BottomHandDock` -> 19 files, 176 tests passed.
- Skipped: full pytest suite, Playwright, `tests/engine` and `tests/factions` (per instructions; read only, for point 3).

Open questions: none.

### Anti-vacuity (attempt 4, points 1 and 2)

Temporary edit-tool reverts in my own files, then restored; the green run is the 491 above.

- Point 1, merged keys not flattened -> `test_kazda_karta_z_wyborami_pokazuje_miejsce_i_gracza` FAILED for official (`exchangeprogram`: `(None, None, None) == (None, None, 'p2')`) and PAX (`const_rider`: `... == (None, 'Industrex', None)`), and `test_fakty_hold_odrzucaja_obce_wartosci_sklejonych_wyborow` FAILED (`... == ('101', None, 'p2')`).
- Point 1, window's system first -> `test_fakty_hold_miejsce_karty_przed_miejscem_okna` FAILED (`'101' == '102'`).
- Point 1, `state.systems` instead of the board -> the walk FAILED for official (`jamming` on 104: `(None, None, 'p2') == ('104', None, 'p2')`).
- Point 2, Offense branch off -> `test_fakty_trafienia_space_cannon_offense_naleza_do_celu` FAILED (`'p2' == 'p1'`).
- Point 2, roller as the fallback -> `test_fakty_trafienia_neutralnych_przypisuje_mowca` FAILED (`'p2' == 'p3'`).

### Attempt 5 - brief, user's yes of 2026-12-24

One small round by Opus (`claude-agent/opus#high`) on the uncommitted code of Attempt 4; the user allowed it beyond the night limit.

- Fault: when the attacker commits to several planets, `window_facts` (`src/core/reaction_pause.py:323-327`) takes the first of them
  (`src/core/hooks/reactions_invasion.py:200-201`). It can belong to a third player, and the Sabotage window then says Ghost Squad (official and PAX) was
  played there.
- Fix: the facts name the landing planet only when exactly one planet was committed to; with several the sentence names the system.
- Test: a real landing on two planets with different owners, Ghost Squad played by one of them, official and PAX.
- Then both reviews, the ticket's `## QA` once by the orchestrator, commit. Never stage T-0899 files with it.
- Not here: all announced targets and the gap in the walk over the cards are T-0901.

### Attempt 5 - result

`window_facts` names the landing planet only when the commit went to exactly one planet; with several, `planet` stays empty and the sentence names the
system. This holds for the Sabotage window and for the "After units are committed" pause, which use the same builder. No frontend change: `windowStory.ts`
already falls back to the system. Backend restart still needed.

Changed files:

- `src/core/reaction_pause.py`: the `planets` branch of `window_facts`.
- `tests/test_card_hold.py`: `test_fakty_ghost_squad_po_ladowaniu_na_kilku_planetach`, official and PAX. A real landing in system 75 (three planets, because the
  official card needs two planets of its player): p1 lands on p3's Abaddon and p2's Loki, p2 plays Ghost Squad. Also a landing on Loki alone, which is still named.
  The PAX `ghost_squad` reason in `_NOT_SHOWN` is reworded.
- `tests/test_reaction_pause.py`: `test_fakty_ladowania_planeta_tylko_gdy_jedna`, the pause after a landing on one and on two planets.

QA (attempt 5):

- `uv run pytest -q tests/test_reaction_pause.py tests/test_card_hold.py` -> 116 passed.
- `uv run ruff check` and `uv run mypy` on the 3 touched files -> clean.
- Skipped: vitest, `tsc`, `eslint` (no frontend change), full pytest suite, Playwright (per instructions).

Open questions: none.

### Anti-vacuity (attempt 5)

Condition edited back to "take the first planet", then restored by editing:

- Red (3 failed, 3 passed): `test_fakty_ladowania_planeta_tylko_gdy_jedna` (`('000', 'Druaa') == ('000', None)`) and
  `test_fakty_ghost_squad_po_ladowaniu_na_kilku_planetach[two_planets-official]` and `[two_planets-pax]` (both `('000', 'Abaddon') == ('000', None)`).
- The two `one_planet` cases are green with and without the fix, as expected: they guard behaviour that must not change.
- Green after restoring: the 116 above.

### Orchestrator close (2026-12-24)

- Reviews of attempt 5 (both Opus, user decision 2026-12-24): `reviewer` APPROVE, `ponytail-reviewer` APPROVE. Their small leftovers are step 6 of T-0901.
- QA, once: the ticket's pytest files plus queued plays, double submit, save migrations, reaction window, Xxcha and Empyrean -> 572 passed; `ruff` and `mypy`
  on `src tests` clean; `tsc` clean; `eslint` clean; vitest game-shell, offers, agenda -> 1244 passed.
- Not done: 1920x1080 look (T-0877 step 4), Playwright, full pytest suite (once per step of the queue).
