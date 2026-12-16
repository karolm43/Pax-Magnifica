# Project Progress — Custodian Engine

Work status between sessions: the stage table, next steps and the newest blocks. Every finished block adds
a short section at the end. Older blocks: `archive/PROGRESS_ARCHIWUM.md` (grep only). When this file passes
40 KB, move its oldest blocks there.

> **Current stage: the AI bot** (`bot/PLAN.md`, tickets T-0007 to T-0013). The referee engine covers all official
> factions and cards; coverage: `POKRYCIE_HOOKOW.md` (generated).

## Engine Stage Status

| Stage | Scope | Status |
|---|---|---|
| Phase 1 | Digital board + God-Mode (data, map, setup, editing, Undo) | ✅ completed |
| F0–F18 | Migration to `ti4_web` frontend + player panels + God-Mode UI + Tactical Window / Player Command Banner | ✅ completed |
| E1–E2 | Phases + turn order + strategy phase | ✅ completed |
| E3 | Tactical action (activation, batched movement, flight replay, Space Cannon, combat, invasion, production) | ✅ completed |
| E4 | Component control (exhaust/refresh) + RMB menu | ✅ completed |
| S | Strategy cards 1–8: primary + secondary (`core/strategy_cards/`) | ✅ completed |
| E8 | REFEREE engine: rule validation + timing windows (T1–T9 + reaction pacing, AFK decay, component mutes) | 🔧 in progress (0 open ruling gaps, 0 unemitted discrete events) |
| C | Central points C1–C9 (architecture guard) | ✅ completed |
| H1–H3 | Hooks: registry, MODIFY/PERMIT/FORBID points, coverage report (703 hooks) | ✅ completed |
| H1b | Reactions with rewind: hold-play (Sabotage) + hold-rewind (HOLD) | ✅ (RULES.md 53.6, 53.7) |
| H4 | Action cards: ACTION + window reactions + drag-from-hand | ✅ 142/142 |
| — | Relics (23/23 active), general technologies (33/33), objectives (80/80 automatic) | ✅ |
| E6 | Agenda phase (voting, tie-breaking, laws); agenda effects | ✅ full phase + official deck effects (50/50); ⬜ Absol (13+60) |
| H5 | Factions: abilities, leaders, PNs, breakthroughs, faction techs | ✅ **all factions** (Waves 1–4 ✅ incl. Ral Nel and Firmament/Obsidian; techs 98/102, leaders 100/102, abilities 73/73, PNs 39/40, breakthroughs 31/31, units 78/90 - `POKRYCIE_HOOKOW.md`) |
| — | Exploration cards & Galactic Events (0/20) | ✅ Exploration (80/80); ⏸️ Galactic Events (0/20, deferred) |
| N | Network: N0 `actor_id` ✅, N1 tokens ✅, N2 projection ✅, N3 saves ✅, N5 part 1 ✅, N4 per-game lock ✅ | ✅ |
| QA | pytest-xdist/testmon, ruff, mypy --strict, E2E Playwright (solo + host/guest), ruling coverage guard | ✅ |

**Next steps (order):**
1. **AI Bot (`docs/bot/PLAN.md`):** the open bot tickets in `docs/tickets/` (algorithm contract, arena, seat autonomy, greedy bot), then B6 (fast state) and the algorithms.
2. **Gaps & audit:** ruling debt (`tests/rulings_debt.json`); `rulings_status.json` has 0 `gap` entries and `OKNA_CZASOWE.md` 0 unemitted discrete events (2026-11-30).
3. **Deferred (user decision 2026-11-27 — not doing for now):** Galactic Events (0/20), Absol agendas (13+60), general binding deals, hyperlanes, global `cannot` arbitration / interleaved `REACTION` offers.
4. **Waiting for the user:** marks in the animation audit (`docs/ANIMATIONS.md` section 2); choices in `docs/plans/pax-karty.md`.

## 2026-12-11, block 55: start-of-combat-round cards at the real round start (T-0311)

- Morale Boost, Fighter Prototype, Skilled Retreat, Emergency Repairs, Reveal Prototype and Waylay
  are now offered at the real start of each combat round: round 1 of space combat in one window
  before AFB (with `COMBAT/START` + Waylay), rounds 2+ before Announce Retreats, ground combat
  before the roll; the window closes when the first step is taken.
- Attempt 2 fixed a reviewer-found leak: when the AFB step ends the combat, `COMBAT_ROUND/END`
  now fires (`phase=afb`) so `Duration.COMBAT_ROUND` effects expire centrally instead of leaking
  into the next combat, and the draw path expires round effects too. Regression tests cover
  AFB-ends-combat expiry, Skilled-draw expiry and the Fighter Prototype bonus applying to AFB
  survivors. Re-review APPROVE; QA 155 passed + legal_windows 45 + yin/mentak 44, ruff/mypy
  clean, audit OK.
- Follow-up nits for the director: pre-existing combat-end paths `battle.py:749` (Thundarian
  resume) and `:2694` still skip `COMBAT_ROUND/END` (same leak class, not introduced here);
  Devotion timing-list note inconsistency in the ticket Result (Devotion checks `phase=='combat'`
  so it never ran at the AFB-end END).
- Restart the backend before manual play (battle window change).
- Next: T-0312, protective pauses before rolls.

## 2026-12-11, block 56: text-vs-code packets v2 (T-0326)

- `src/audit/text_vs_code.py` gained `--v2` (v1 default unchanged): selects only unclear/conflict
  components from v1 results (273 selected: unclear 268, conflict 155, in 191 packet files under
  `fuzz_reports/text_vs_code_v2/` + `index.json`), one self-contained block per component (card text,
  rulings, registration, effect/form bodies, `src/core` helpers to depth 2, constants with full
  consuming calls), UTF-8 header, v2 evidence instructions (unclear only with `need:`), and
  `--keys`/`--depth`/`--limit`.
- Attempt 2 fixed full-key registration search (`declare_superseded`/`declare_core_rule` lines) -
  all 11 previously empty blocks now filled, grep `No code block` = 0. Re-review APPROVE; QA v2/v1
  runs reproduce 273/191 and v1 835/81+855/99, pytest 17 passed, ruff/mypy clean,
  `docs/audit/text_vs_code` untouched.
- Follow-up nits: `_resolve` unique-name fallback adds unrelated helper bodies (309 blocks,
  pre-existing/intentional), `_chunk` evaluated twice, `declare_core_rule` roots stop at plumbing
  for some units.
- Next: T-0328 second review run on v2 packets for the director.

## 2026-12-11, block 57: moment priority in R54 (T-0335)

- R54 §54.17 now states moment priority (all WHEN plays before AFTER plays, `R_abilities.md:14/62`)
  with phase order only within one moment, a Veto-vs-rider example, and A6 (one pending queued play
  per player, user decision 2026-12-11); §54.12 merged agenda pause points to the inner order;
  §54.13 `unless something changes` labelled user-decision implementation of the comeback rule.
- Docs-only, blocks nothing now - unblocks T-0316 coding against the correct order. Reviewer
  APPROVE; QA rulings `R_abilities` preview, 16 passed, `src.audit` OK.
- Follow-up nits: citation `:14` is a ruling ID (`rules-reference/14`) not file line 14 - mixed
  notation; Veto example mechanically assumes Veto queued before rider.

## 2026-12-11, block 58: sabotage/3 status notes matched to ruling (T-0336)

- `tests/rulings_status.json`: sabotage/3, 3.1 and 3.2 notes now match
  `C_action_cards.md:473-475` — targets and variable cost are announced/validated before
  the Sabotage hold and stored in `HeldPlay` params, technology is announced later.
  The stale entries were removed as they are now covered by an `@ruling` test, like
  sabotage/4 and sabotage/5.
- New test in `test_rulings_ac_meta_rules.py` locks params-at-hold-start and paid/run
  from stored params on release (Spy target, Impersonation cost 4). No engine change —
  the code already agreed; the anti-vacuity scratch check was verified and restored.
  Reviewer APPROVE (anti-vacuity reproduced independently by monkeypatch); QA 80 passed,
  ruff/mypy clean.
- Follow-up nits: `assert held_play is None` is trivially true due to the pure clone (the
  raised error is the real guard); plagiarize/3 still carries the same stale "before
  deciding targets..." sentence contradicting its ruling — out of this ticket's scope,
  candidate for its own ticket.

## 2026-12-11, block 59: Reactions popover tidied (T-0337)

- Presentation-only tidy of the Reactions popover (executed by builder on Muse Ember #high
  as designer substitute per user decision 2026-12-11, style-checked by reviewer): headed
  sections Pass in advance (with duration-lapses explanation) / When to ask me / Combat /
  Agents & abilities / Never asked about / How it works; trigger summary humanised to row
  labels. CSS and `CooperativeSettings` unchanged, existing classes/ds components reused.
- Muted components are now listed under Never asked about with duration labels and removable
  via the same `postReactionPrefs` `mute_components` null endpoint as the in-banner quick
  pass (no backend added); the AFK line renders when the projected boolean `afk` is true
  (no strike count is projected — deviation disclosed in the ticket).
- QA: tsc/eslint clean, vitest TurnControls 27 passed; reviewer APPROVE.
- Follow-up nits: `DURATION_LABELS` duplicates literals in `durations()` (two sources can
  drift — canonical-label goal); section wrappers use div instead of the section+aria-label
  pattern from `CooperativeSettings`; mixed indentation in new wrappers; chip aria-label
  hides mute duration; AFK test queries by text not role; ticket AFK wording should say
  boolean.
- Frontend-only change — no backend restart needed for this ticket.

## 2026-12-11, block 60: second text-vs-code review on narrowed v2 packets (T-0328)

- Review run by Muse Ember workers in read-only waves (official explores 68, official action
  cards/technologies 56 rows, official rest 75, PAX agendas 26, PAX rest incl. objectives/ffac2 46,
  naaz leftover 1 + `ion` row fix). Final generated SUMMARY: official 201 match, PAX 72 match,
  total 273, 0 mismatch/missing/unclear, 0 malformed.
- Inventory: 191/191 packet files have a result file (one missing `explores:ion` row appended
  after the check). Orchestrator spot-check appended to SUMMARY: match 8/8 (5 random, seed
  20261211, + 3 priority signals `ffac2`/`command_armada`/`absol_naaz_mech_space`);
  mismatch/missing: none exist, so no sample is possible.
- Unclear v1 803 -> v2 0, no depth-3 follow-up needed. Suspects for the director remain the v1
  mismatch/missing lists; v2 found no new mismatches. One packet artefact flagged in-row
  (`agendas_18` schematics PAX text merge).
- QA: packets regenerated 273/191, pytest `test_text_vs_code` + `test_tickets` 23 passed.

## 2026-12-11, block 61: quick reaction windows on by default for every game (T-0332)

- Quick reaction windows are now the default for every game: `GameState`
  `quick_reaction_windows=True`, `reaction_jitter_seconds=8.0` canonical literal
  mirroring `DEFAULT_BLUFF_SECONDS` (a back-import would be circular). UI-created
  games are unchanged (they already opt in via `configure_jitter`); bot/arena/API
  games now get quick close + bluff auto-pass too.
- All-auto-passed pauses close at `closes_after` (the latest bluff moment), never
  instantly at open; a manual last answer closes immediately; no close path depends
  on holding a playable card (no hand leak).
- Attempt 2 pinned the old defaults in the fallout tests (`test_reaction_pacing`
  jitter=0, `test_reaction_prefs` jitter pins, `test_card_hold` `quick=False` x2 +
  pacing `jitter_ignored` pin) and corrected R54:68,75,77 to the new defaults
  (historical decision dates kept).
- Re-review APPROVE; QA 72 passed (`reaction_pause`/`legal_windows`/`tickets`) +
  95 (`pacing`/`prefs`/`card_hold`/`bluff`/`window`) + ruling coverage 10,
  ruff/mypy clean.
- Follow-up nits: `test_reaction_pause.py:53` comment "passes don't shorten" is
  stale under the new defaults (the test pinned at :219 was missed there); R54:55
  "Passes shorten nothing" should be scoped "Without Quick windows" like :75;
  `game_state.py:1884` comment says bluff 50-100% but `BLUFF_MIN_FRACTION` is 0.25
  (pre-existing).
- Restart the backend before manual play (default behaviour change).
- Next: T-0312 can start (shared `test_reaction_pause.py` now free);
  T-0333/T-0338 follow.

## 2026-12-11, block 62: agent model definitions on Muse Ember #high (T-0339)

- All five worker definitions — builder, explore, rulings, scribe, briefer — now route to
  `muse-ember-1.1-free#high` on disk and committed (`6b8af0b6` builder/explore/rulings/scribe;
  `4501d71` briefer): explore's `#low` gone, the `#hig` typo from hand edits fixed, briefer's
  DeepSeek line replaced.
- The harness refuses agent edits under `.opencode/agents/` (permission denied, T-0286/T-0331
  precedent), so the user applied the model lines and the orchestrator committed them; scribe's
  attempt recorded the exact replacements and the T-0331 follow-up note.
- User decision 2026-12-11: `.opencode/agents/orchestrator.md` is NOT changed (its description
  still says "via DeepSeek builders"); the ticket closed done on that basis. Reviewer SubQ
  `#high`, director Opus `#high`, orchestrator/designer Opus `#medium` unchanged.
- QA: `rg ^model:` shows all five workers on `muse-ember-1.1-free#high`, `test_tickets` 6 passed.

## 2026-12-11, block 63: WebSocket reconnect backs off on permanent seat rejection (T-0341)

- Frontend-only, in `useBackendPush`: the reconnect now reads the close code. A permanent seat
  rejection (4401: token rotation / kick / new lobby) backs off 10s -> 20s -> 40s -> 60s cap,
  repeating — never a hard stop, so a re-issued seat token still recovers without a reload.
  Transient closes keep the fast 2s retry; a successful `onopen` resets the backoff and still
  invalidates active queries for resync; unmount cancels pending retries (closed-flag semantics
  unchanged). HTTP polling fallback untouched.
- Tests prove the boundary timings (1999/2000 ms transient, the capped 4401 sequence with no 2s
  retry, open-reset, unmount cancel). Reviewer APPROVE (nit: `event?.code` optional chaining
  though `CloseEvent` is always supplied — harmless). QA: tsc/eslint clean, vitest network
  folder 37 passed.

## 2026-12-11, block 64: Vite dev ws-proxy teardown noise silenced (T-0340)

- `frontend/vite.config.ts` gains a `customLogger` wrapper that filters only ws proxy
  error/socket error messages whose code/message/stack contains `ECONNABORTED`/`ECONNRESET`/
  `EPIPE` (logger level, because Vite 7.3.7 attaches its own proxy error listeners after user
  configure hooks, so a configure listener could not suppress them); proxy target/rewrite/ws/xfwd
  unchanged, real failures (`ECONNREFUSED`) still surface.
- Verified by a live dev-server probe (real config + synthetic WS backend + abrupt terminate:
  baseline 10 teardown lines -> 0 with the fix, backend-down `ECONNREFUSED` still surfaces,
  filter-disabled anti-vacuity back to 10); the literal browser tab-close check was substituted
  by the probe, recorded in the ticket. Reviewer APPROVE; QA tsc (app+node) clean, build OK,
  eslint `vite.config` clean.
- Follow-up nits: unconditional `customLogger` makes `--logLevel`/`--clearScreen` flags ignored;
  substring matching over the stack could hide a genuine error containing those codes
  (`ECONNREFUSED` still surfaces by design).
- Frontend dev-config only — no backend restart needed for normal play.

## 2026-12-11, block 65: protective pauses before combat and invasion die rolls (T-0312)

- Protective pauses now open before every die-roll-closed window: start of combat
  round (round 1: `COMBAT/START` + `COMBAT_ROUND/START` + before-AFB as ONE grouped
  pause), after combat roll (Fire Team; Scramble only in its AFB branch), end of
  last combat round (Emergency Repairs), start of invasion (Bunker) and after units
  committed (Parley, Ghost Squad), with English banner labels.
- New `require_no_reaction_pause` gates in invasion bombard/commit paths/advance
  (combat steps already gated). Regenerated `ACTION_CARD_WINDOWS` slips 0
  (16 cards/set waits) and `COMPONENT_WINDOWS` slips down to 13/12, rewind 0.
- Attempt 2: Mentak flow fixture fixed to real `dh1` id (the pause correctly
  surfaces unknown ids — fixture was wrong, pause not weakened), redundant
  `_enter` Space Cannon gate removed (advance already gates), `KIND_AFB` constant
  instead of literal, gate tests for `apply_commit_from_planets`/`apply_deploy_commit`.
- Re-review APPROVE; QA: `reaction_pause` batch 75 + combat/invasion/flows batch
  353 + `component_windows` 20 + `legal_windows` 45, fuzz smoke green in Attempt 1
  (71 passed, rerun after worker crash), ruff/mypy/audit clean.
- Follow-up nits: ticket main Result still lists the `_enter` gate (Attempt 2
  section corrects it, stale `:964` ref); deploy-gate anti-vacuity inferred, not rerun.
- Restart the backend before manual play (new pause gates).
- Next: T-0333/T-0338 (`reaction_pause` free now); T-0313 depends on this ticket.

## 2026-12-11, block 66: PAX Ghost Squad reacts to the holder's own commit (T-0313)

- PAX Ghost Squad (`bsp_ghost_squad`) now triggers on ANY player's commit, including the
  holder's own: declaration subject OTHER -> ANY in `reactions_invasion` (variant
  BLACK_SPECTRUM mechanism; `R_abilities.md:65` "a player" may be the resolving player).
  Official `ghost_squad` keeps OTHER and still refuses its holder's own commit.
- New test proves PAX place+move resolves after the holder's own commit and official refuses
  the same state; `@pax_ruling C_action_cards/ghost-squad/9` closes the previously red
  PAX ruling-coverage guard.
- QA: 172 passed (PAX action cards + invasion reactions + combat-move rulings + PAX ruling
  coverage), ruff/mypy/audit clean; reviewer APPROVE.
- Follow-up nits: the official-refusal half does not pin that the `_ghost_ready` condition
  itself is true (the refusal could pass for the wrong reason after future condition
  changes); stale line refs in the ticket Context.
- Restart the backend before manual play (invasion window change).
- Next: T-0316 queued plays unblocked (T-0312 + T-0313 + T-0315 all done).

## 2026-12-11, block 67: grouped reaction-pass record published to Activity on pause close (T-0333)

- When a reaction pause closes, Activity gains one grouped `reactions.passed` record
  naming who passed in that window (label + passer ids), emitted exactly once at every
  settled close site (manual / expiry / quick-settle at `closes_after`); zero-passer
  windows publish nothing (seq not consumed).
- Players who played an action or promissory card during the window are excluded
  (window-scoped played set on `ReactionPause`, marked centrally on successful plays
  incl. before `card_hold.begin`, redacted in visibility).
- Published order is the pause eligible/seating order, NEVER pass order — Attempt 3
  fixed an order leak where auto-pass prepend vs manual append would reveal who held
  a playable reaction; no auto/manual marker anywhere, nothing shown while open.
- Frontend renders grouped `<names> passed · <label>` via the existing name helper;
  `R54:57` updated to state post-close publication.
- Re-review APPROVE; QA targeted-only per CPU load (backend 180 passed incl. real
  pass-then-play exercise + seating-order regression, frontend vitest ActivityPanel 93,
  tsc/eslint/ruff/mypy clean).
- Follow-up nits: `R54` sentence "never a player who played" is stronger than engine
  coverage (faction-component uses unmarked — deferred question for T-0316, accepted
  literal reading); no all-played-window test (seq-not-consumed verified by reading);
  `_KEEP` cap duplicated in `reaction_window` (acknowledged comment).
- Restart the backend before manual play (Activity/pause change).
- Next: T-0316 queued plays can start (`reaction_pause`/`game_state` free after commit);
  T-0334 depends on this ticket (done).

## 2026-12-11, block 68: neutral waiting surface during reaction pauses (T-0334)

- Waiting viewers no longer see eligible-name lists during reaction pauses: 'may react'
  chips and the battle flow now show a nameless `Reaction window: <label>` group via the
  shared `waitStatus` in `waitReasons.ts`; the deciding player, own-passed state and
  non-pause waits (which still name the decider) are unchanged, and the battle overlay
  own-passed compensation is preserved.
- Stale hand-dependent copy removed (`reactionWindowParts` no longer says the engine
  passes when no card can react; banner comment neutral); `ReactionQuickPass` shortcut
  wording aligned to the T-0337 canonical 'Ask me only when it concerns me'
  (`aria-pressed` unchanged). Executed by builder on Muse Ember #high as designer
  substitute (user decision 2026-12-11), strict style reuse — existing classes/components,
  no CSS, new components or backend changes.
- QA: tsc/eslint clean, vitest game-shell 450 + waitReasons/battleStatus 19 passed;
  reviewer APPROVE.
- Follow-up nits: `HeldPlayBanner.tsx:14-18` stale 'Silnik sam pasuje...' comment
  (comment-only, out of steps); `waitReasons.ts:48` regex-coupling to the backend
  'may react:' prefix; held_play summary left with no subject ('Waiting for - may
  respond...'); battleStatus test lacks an explicit no-names assertion.
- Frontend-only change — no backend restart needed for this ticket.

## 2026-12-11, block 69: queued plays in a protective pause resolve in rules order (T-0316)

- Plays made during a protective pause queued privately (`QueuedPlay` on `GameState`,
  survives pause end) in new `src/core/queued_plays.py` (plus `game_state.py`,
  `reaction_window.py`/`step_settle.py` drain): resolved after the pause in rules order —
  WHEN before AFTER, then one-per-player-per-pass interleave (ordinal+chain state,
  window-age primary), re-pause after each resolution. Attempt 2 drain loop fixes
  quick-close stranding; Attempt 3 window-scoped played exclusion for the T-0333 pass record.
- A6: one pending play per player (second refused with private notice, stays in hand);
  illegal-at-resolution/window-gone plays return to hand with private notice. Reserved cards
  excluded from playability/discards (incl. random/first-N `card_draw` paths)/transactions/Hold
  (`action_cards.py`, `card_draw.py`, `hand_limit.py`, `transaction.py`, `card_hold.py`,
  `promissory_play.py`, `faction_components.py`); bots pass with queued plays and queued cards
  leave their legal plays (`engine/legal.py`, `legal_social.py`).
- Queue private in visibility/web-data (`visibility.py`, `web_game.py`): own `queuedPlays`
  kind/id/name only, seq and bookkeeping zeroed for every projected viewer incl. empty-state
  branches (Attempt 4 seq redaction); component return notices no longer claim a hand.
- User decision 2026-12-11 Option A recorded in the ticket: DURING/INSTEAD/no-spec faction
  components queue sorted by the open pause moment (recorded assumption, no code change).
- QA: re-review APPROVE; targeted only per CPU load — queued batch 366 passed/4 skipped
  (+1 pre-existing provider-attribution line-drift failure, untouched), ruff/mypy/audit clean;
  fuzz smoke + full non-engine suite DEFERRED until CPU is free (recorded in the ticket).
  Tests: `test_queued_plays.py`, `test_action_card_windows.py`, `test_activity.py`,
  `test_flows_action_cards.py`.
- Nits: stale-pause drain docstring wording; seq-zeroing safety relies on the A6 one-entry
  cap (`simulate.determinize` note); `_KEEP` duplication; `_window_live` private access.
- Restart the backend before manual play (queueing/default behaviour).
- Next in chain: T-0317 queued-plays UI, T-0338 bluff-hash (both after this commit; shared
  `reaction_pause`/`game_state` files).

## 2026-12-11/12, block 70: close-out wave 1 (T-0347, T-0352, T-0349, T-0299, T-0318, T-0350, T-0317, T-0344, T-0342)

- T-0347 `2eb19408`: Reactions panel copy matches quick windows default.
- T-0352 `73517f47`: text-vs-code v2 summary lists 110 never re-reviewed keys; `md_base`/`md_c1`
  superseded (follow-up queued: generator lacks `superseded` verdict).
- T-0349 `57bf73bd`: WebSocket accepts then closes an unknown seat token with 4401.
- T-0299 `f39fbaf3`: font guard 12 px across CSS and TSX + base `small` rule.
- T-0318 `0986c331`: Parley returns every unit committed to the planet this invasion
  (Quantumcore shares it); Political Stability initiative test.
- T-0350 `8c019b78`: gate row D counts failure dumps as dumps; row B official/PAX prefix
  (`GATE.md` regenerated after T-0353).
- T-0317 `0f95b307`: hand + banner show a queued play.
- T-0344 `c980dad0`: agent playtest harness (`npm run e2e:playtest`, `scripts/playtest_sheets.py`);
  smoke run pending.
- T-0342 `08a6e952`: full app review REPORT (`docs/audit/full_app_review_2026-12-11`, slices
  S-01..S-54 for the director, spot-check 5/5).
- In progress: T-0353 (queued-play privacy, attempt 2 — orchestrator decision: a queued play looks
  exactly like a pass from outside, pending director review), T-0343 (dev lag: React Compiler
  in dev; StrictMode kept with opt-out pending measurements).
- Known red at HEAD: `tests/factions/test_rulings_yin.py::test_devotion_sustain_potem_direct_hit`
  (fixed inside T-0353).
- Restart the backend before a manual game (WebSocket route changed).

## 2026-12-12, block 71: close-out wave 2 (privacy/pause chain, T-0342 follow-ups, T-0365..T-0397)

- Privacy/pause chain: T-0353 `a914dad4` (+ attempts 7-10) queued plays leak nothing; legal enumeration
  respects pauses, probe mirrors resolution legality. T-0346 `770f5d46` grouped pass record; T-0348
  `99e25fdc` combat pauses; T-0324 `d9f63adc` (+ follow-up `0c01e458`) strategy-start pause; T-0398
  `f30c8aaf` agenda-vote/turn-start pauses; T-0399 `8c9bf32f` research pause (+ live-pause follow-up
  `f37c0f99`); T-0400 `582904ae` tactical move-step pauses; T-0401 `85af4ed3` Ambuscade pause; T-0351
  `5ea62b4c` nits; T-0338 `36cd85d4` bluff timing; T-0087 `21c1ced1` + `86902742` player-facing errors;
  T-0402 `bc243587` row C unreachable 0.
- T-0342 follow-ups all done: T-0354 user rulings, T-0355/T-0356/T-0357 behaviours, T-0358 sweep attribution,
  T-0359 archetypes, T-0360 row-B leftovers, T-0361 planet flows, T-0362 via-unit, T-0363 Tribunii, T-0364
  text-vs-code v3 (91 match/0 mismatch/19 n.a.), T-0403 frontend errors, T-0404 Activity headlines, T-0405
  mirrors trimmed (+ attempt 3 text/URL localization), T-0406 superseded verdict.
- All 33 PAX ruling slices T-0365..T-0397 done (one commit per ticket; status file cleaned in bulk at
  T-0371/T-0375/T-0390/T-0393/T-0394/T-0384 closes). Fixes along the way: Archived Secret, Magen same-system,
  Assault/Psychoarchaeology, Emphidia, Taivra cut, JR/Lightrail/Reconstruction, Scepter `token_source`,
  Minister of Policy central-mechanic fix.
- Final QA at HEAD `8833dc34`: full non-engine suite 10663 passed (`demo_tiles` excluded only in worktrees:
  gitignored images); fuzz subset serial green (seeds 1/2/11/125, `first_rejected {}`); legal_windows 46;
  ruff+mypy clean (838 files). Gate regenerated: A GREEN, B untested 96/121 broken 0, C GREEN slips/unreachable
  0, D stale dumps (T-0257), E/F not run.
- Remaining, in that order (CPU alone): T-0294 window sweep, T-0344 smoke run, T-0345 agent playtest, T-0257
  fuzz corpus; T-0343 waits for the user's 2-min Live check. Kept todos behind xfails are listed in the tickets
  (bribery/5, quantumcore/2, dannel/7, tactical-bombardment/3+5, colonial/4, economic/1, minister-of-industry/1,
  discretionary/2, emergency/6, wormhole-research/4, agenda-phase/1+3, moll/6, valkyrie/3, assault-cannon/6,
  fleet-logistics/8, space-dock-ii/1, lazax/1, bioplasmosis/2, scc/1, t-ro/5).
- Backend restart required before manual play (pause/queue/legal changes).

## 2026-12-12, block 72: PAX xfail fixes + user decisions 2026-12-12 (T-0407..T-0416)

- T-0414 `7556719a`: ten PAX points rewritten in place with the user's 2026-12-12 decisions (nine `[U]`,
  SCC `[C]`); no point ids shifted. R53 now says the Tactical Bombardment card player chooses the planets.
- T-0407 `2910d996`: Quantumcore gives one red and one yellow prerequisite but still counts as one technology.
  T-0408 `bcaf87c1`: under PAX Assault Cannon a galvanized die rolls twice too; AFB dice stay single.
  T-0410 `8b3356dc`: Bribery blocked under PAX Representative Government; Colonial Redistribution takes the
  fewest VP among the other players; Minister of Industry +4 through `is_space_dock` on every dock variant.
- T-0413 `47c2cc7c`: under PAX rules a player who cannot vote goes to `blocked`, not `abstained`, so
  abstainer effects miss them; official games are unchanged. T-0412 `e8707302`: during Discretionary
  Spending the Agency Supply Network offer waits until the menu ends, then excludes units that produced.
- T-0411 `2a9b0c82`: Wormhole Research capacity check. T-0409 `80e24e3a`: PAX Fleet Logistics carries
  chosen fighters and ground forces up to capacity; over-capacity cargo is refused before anything is spent.
- T-0415 `6ab8ba21`: eight decided xfails (ten points) became real tests. No code change was needed; the
  code already matched every decision. T-0416 `467ef486`: each Emergency Session copy is discarded right
  after the agenda it granted resolves, with the discard shown in Activity.
- The SubQ reviewer caught real bugs in three of these: T-0411's first version deadlocked the reaction
  window (now a test-only fix through the central settle path, production docstring only), T-0409's fighter
  test was broken (it scanned cargo as well as the moved ship), and T-0416 counted agendas off by one at
  COMPLETE when a kept copy was still in play.
- Open follow-ups for the director: Activity still says "abstained" for a PAX unable voter
  (`describeActivity.tsx:1078`); the "after agenda revealed" proxy at `reactions_agenda.py:153` stays open
  after an unable voter's pass (untested); two ASN holders both producing during Discretionary Spending is
  untested; the `[C]` point at `C_leaders.md:120-121` restates dannel/7; `battle_units._rolls_twice` is a
  HOOK-CANDIDATE (it infers doubling from the hook value).
- Remaining strict xfails todo: `space-dock-ii/1` and the stale `R_absol_rules/8-agenda-phase/1` todo.
- Restart the backend before a manual game (backend changes in this block).

## 2026-12-12, blocks 73-74: window wave, flow coverage, playtest harness (T-0420..T-0445)

- Solo games no longer wait: with one human seat there is no bluff schedule, so unused windows close at
  once (T-0421). A secondary its player cannot pay is skipped instead of prompted, and Activity says why
  (T-0420 rules, T-0422 code).
- Reaction banners show Play/Use for the viewer's legal reactions next to Pass, without a second prompt
  (T-0423); "What just happened" lists the last public moves in decision windows and banners (T-0424).
  Shortcuts: Shift+E end turn, L Activity, C chat, R transaction, M home (T-0425). Polish: free 2-for-1
  production hint, Predictive Intelligence countdown, Played badge name (T-0426); strategy cards are
  pick-then-confirm (T-0427).
- Flow coverage T-0428..T-0432: API scenarios for every untested action card, technology and unit upgrade,
  agenda, planet, relic and Thunder's Edge plot in both content sets; gate row B untested 96->8 official
  and 121->13 PAX, broken 0.
- Window review T-0433..T-0444: banner top slot, decision windows never stacked or over the top bar, battle
  window footers, clipped panels (Harrow, Space Cannon, agenda, score), full names wrap, the production
  grant opens above the battle window, faction components scoped to the open pause, one primary only in
  the ESTABLISH dialog (T-0439), Diplomacy planets picked on the map, command token piles, sweep checks
  for all of it.
- T-0445 playtest harness: leaves the setup screen and logs failing requests per shot.
- Open follow-ups (orchestrator notes in `docs/tickets/QUEUE.md`): per-set `@covers`, hacan xdist flake from
  T-0381, Custodia Vigilia unreachable, bluff-probe 422, PromptDock outside the floating stack, superseded
  `md_c1`/`x89`, shared pill position.
- Next: T-0294 window sweep re-run, then T-0345 playtest (clear old screenshots first), then T-0257.
- Restart the backend before manual play (backend changed).

## 2026-12-13, block 75: window fixes wave 2, regressions, per-set flow coverage

- Custodia Vigilia Favour before Imperial secondary (T-0447).
- Official Assail +1 reaches Activity incl. Harrow/PAX Tactical Bombardment (T-0448).
- Early pause release: 200 `released=false`, not 422 (T-0449).
- Executive Order unable-voter pass closes reveal window; R51 (T-0460/T-0461).
- M via `web-data` `homePosition`, Keleres too (T-0463).
- Regressions: T-0441 hid Sucaban/Tellurian/Munitions (T-0464); T-0422 stale Archon
  test + crisis literal (T-0465); xdist registry flake (T-0450).
- Windows: PromptDock in stack (T-0456); shared pill tray, minimized dock keeps
  picks (T-0457); trade table by container width (T-0458); focus on restore (T-0462).
- Audit: superseded techs/objectives swept (T-0451); per-set `@covers` (T-0452);
  `@pax_ruling` credit (T-0453); exploration flows (T-0454); heavy-token sweep state (T-0455).
- Gate B: official untested 20, PAX 10 (mostly objectives w/o ruling section).
- Restart backend for manual play (T-0447, T-0448, T-0449, T-0461, T-0463).
- Next: T-0459 (index rebuilt, run `e2e:windows`), lobby T-0466..T-0476, then T-0345/T-0257.

## 2026-12-13, block 76: lobby, home and public pages (T-0466..T-0483)

- Commits `a94639c9..952fa7f2`. T-0466 rules: lobby house options (VP 10/12/14,
  host-fixed or random first speaker, faction pool, draw two, undo policy, time
  presets) in R24/R28/R41/R44/R58.
- Backend: T-0467 VP target + `speaker_index` on new game; T-0468 undo policy
  Everyone/Host only/Off (new `GameState.undo_policy`; local mode counts as host);
  T-0469 faction pool + server-dealt draw two (`POST /lobby/deal-factions`);
  T-0470 lobby chat + settings log.
- Backend: T-0471 richer listings + read-only spectator watch (`POST /lobby/watch`,
  `MAX_SPECTATORS` 16, seatless viewers get empty hand/offers/transactions — a
  private-hand leak found in review was fixed before commit); T-0477
  `GET /saves/{name}/story` read-only public save story.
- Frontend: T-0472 Transmission home hero (random faction order seeded once,
  whole portraits, speaker icon, auto channel change with pause); T-0473 lobby
  room state hooks + draft persists host settings; T-0474 one-screen lobby room
  replacing the step wizard; T-0475 lobby browser tabs/search/filters/spectating;
  T-0476 rich lobby rows.
- Frontend: T-0478/T-0479 "Your saga" chronicle cover card with shared
  `chronicleTokens.css` and `keyMomentCaption()`; T-0480 shareable `/codex`,
  `/library`, `/round`, `/news` routes; T-0481 Faction Codex; T-0482 How a round
  works timeline; T-0483 What's new page.
- e2e: 3 pre-existing failures fixed in specs (Take-button strategy pick after
  T-0427, board-rotation cold-start timeout); full e2e 12/12.
- Model trial: designer tickets ran on Muse Ember
  (`opencode-go/muse-ember-1.1-free#high`) instead of Opus; reviewer scores
  6-9/10 — good on small/medium UI with review rounds, weak at noticing what a
  large rewrite drops (T-0474 first pass 6/10) and at visual issues only seen
  on screen.
- Restart the backend before playing (new routes and `GameState` field).
- Next: T-0459 window sweep (CPU alone), then T-0345 agent playtest, then
  T-0257. Follow-ups for the director are in `docs/tickets/QUEUE.md` rows
  T-0469..T-0483.

## 2026-12-13, block 77: window verification sweep and agent playtest (T-0459, T-0345)

- T-0459 `1fcabbae`: verification window sweep after blocks 74-75: 537/537 saves,
  0 failed loads, 1.1 h; Ember eye review + Opus verification. Old items: 14 gone,
  7 still present, 1 not reached. 13 confirmed open findings (groups A-K plus S1 wrong
  component "Riftmeld" for The Stillness of Stars offer, S2 invasion SCD buttons out of
  reach). Gate row E 22 -> 13. Sweep artifact: flows saves keep quick reaction windows +
  fake-clock `opened_at`, so ~25 flows reaction keys photograph with the pause already
  released (fix sweep). Report `docs/audit/2026-12-13/WINDOWS_VERIFY.md`.
- T-0345 `ee9da5b9`: agent playtest, four full bot games (official 4p/6p, PAX 3p/6p),
  all ended with a winner, 0 stalls, 3.0 h; 518 sheets read by 28 Ember workers, one
  Opus verifier per game. 21 confirmed findings PT-01..PT-21; top: PT-15 PAX public
  objectives show official text next to PAX thresholds (Imperial/Status skip
  `getPublicObjective`), PT-16 reaction banner names the follower as having played the
  strategy card (`src/core/reaction_pause.py:239`), PT-03 strategy windows open over
  unfinished exploration/relic scenes, PT-01 card reveal banner above decision windows.
  Rejected: Keleres Ship cap, L1Z1X "[0.0.0]" names, Jol-Nar 9 cards (PAX Neural
  Motivator). Harness fixes: end shot too early, 400 ms settle, parked mouse, sidecar
  read after shot. Gate key `playtest_agent` = 21 (row F stays user's game). Report
  `docs/audit/playtest_2026-12-13/REPORT.md`.
- Next: director turns WINDOWS_VERIFY (13) and playtest (21) findings into fix tickets;
  T-0257 greedy night run waits (its own condition: after window fixes) — user to confirm.

## 2026-12-13/14, block 78 (part 1): fixes from the window verify + agent playtest

- Backend chain first: T-0486 `3033a794` offers/held/queued plays resolve their hook by a
  stable `hook_id` (old saves by `seq`; fixes the Riftmeld-vs-Stillness-of-Stars offer and
  neighbour confirm labels); T-0484 `9d2fcd72` reaction banner "X follows Y's <card>" for a
  strategy secondary; T-0485 `54fd6252` stale/early window releases answer 200
  `released: false`, and the held-release probe no longer counts as presence, so AFK
  strikes still count.
- Frontend builders: T-0489 `64746e2b` Politics/PlayerChip colour names, capped Leadership
  gain, no contradictory movement hint; T-0490 `e16b0734` strategy windows wait for
  exploration/relic scenes, loading shows the card header; T-0488 `c45c0c87` Status +
  Imperial PAX objective text, system names, game-over reason in Status/Victory/coach;
  T-0487 `0fc029b7` exploration reveal names the explored planet or frontier system;
  T-0502 `c251ae01` left panel offers line only with an own offer, collapsed plate shows
  the full name.
- Designers (Muse Ember, one at a time): T-0491 `184a506d` card reveal banner collapses to
  a chip (decision window or 6 s) below the reaction banner; T-0492 `fbd0075c` hand dock
  zone clears the strategy slot, hand-limit hint and 9+ cards cue in the dock, whole-word
  card names; T-0493 `cec6c7d6` "Your cards" chip sits above the turn panel, dice toast
  above the hand dock.
- T-0501 `909dc759`: playtest harness — Victory end stages, settled frames, parked mouse,
  state read before the shot (smoke run still pending, CPU alone).
- Reviewer nits for the director are recorded on the `docs/tickets/QUEUE.md` rows.
- In review: T-0500 (attempt 2; window sweep frozen clock + re-stamp on load, sweep only).
- Next: designers T-0494..T-0499 one at a time; with the CPU alone, T-0500's narrowed
  sweep (`AUDIT_ONLY=reactionPause,heldPlay`) plus the deferred visual checks of
  T-0491/T-0492/T-0493 at 1366x768 and 1920x1080, and the T-0501 smoke
  (`PLAYTEST_GAMES=pax-3p npm run e2e:playtest` +
  `uv run python scripts/playtest_sheets.py`); then T-0257.
- Restart the backend before manual play (new `GameState` fields from T-0484/T-0486,
  routes from T-0485).

## Block 79 part 1 (2026-12-14): playtest/window fixes, gate B green

- T-0503 objective condition tests: gate row B green for official + PAX.
- T-0505 rules notes in R44/R54/R28; T-0522 human playtest checklist.
- T-0514 spectators see no offers; "Not now" is per game.
- T-0516 round-end hero scenes via a stage key.
- T-0494 battle window header/cue/tags; T-0517 shared Activity filter.
- T-0495 floating windows bounded; T-0496 Decisions column yields.
- T-0518 Leadership cap headline + picker a11y; picker test had been red since `95a09fe9`.
- T-0506 Raid Formation resolves the final AFB dice; save schema 2 -> 3 and the bot
  waits for the choice.
- T-0507 0 PAX todo left; Arbiter map text fixed.
- T-0508 superseded Codex originals filtered.
- T-0509 Imperial deferred secondary goes through the timing API.
- T-0497 strategy dock steps aside from map-pick targets; T-0498 invasion hint + grouped chips.
- Designers from T-0498 on run on Muse Ember (user decision 2026-12-14).
- Next: T-0499 -> T-0520 -> T-0521 (designer, Muse Ember), then backend
  T-0510 -> T-0511 -> T-0512 -> T-0513, T-0515, T-0519, T-0504 (CPU alone), T-0257 last.
- Restart the backend before manual play (save schema 3 from T-0506).

## Block 79 part 2 + block 80 (2026-12-14): lobby draft table, faction preview, scene shell

- Lobby offers/start (T-0511 `5a4f35d4`): draw-two offers secret per seat, host cannot
  rewrite them, families dealt fairly; start refused (422) until each human picks
  from its own offers (bots exempt).
- Lobby lifecycle/chat (T-0512 `4db0cb68`, T-0513 `a92ebd53`): persisted `game_started`
  blocks join/chat/draft after start (409); spectators expire after 120 s, speaker in seating
  order, `?watch=1` never overwrites a seat token; chat log on `core.chat.ChatLog`, `seq` monotonic.
- Lobby draft table (T-0527 `a94e87ed`, T-0528 `a7734c30`): dark seat list left with
  Start pinned, portrait faction board centre, map right with Settings/Chat tabs under
  it; old picker removed -- a tile opens the faction preview.
- Faction preview/starting techs (T-0525 `93211b61`, T-0526 `72921807`): router-free
  `FactionPreview` shared by Codex and lobby -- large flush portrait, one scrolling
  column, pinned prev/Choose for seat N/next; Winnu picks 1, Argent 2 starting techs.
- HUD/windows (T-0499 `3951e87c`): production max badge in flow, never over a unit name;
  Status gets a more-below cue; Technology panels are a clip frame with padded inner
  scroll, clear of the cut corners. Bottom stack fits at 1280 (T-0520 `b1bbbac3`).
- Focus/scene shell (T-0515 `b4167c61`, T-0529 `0ea96111`): focus returns after scenes
  and pill restores; exploration/relic reveal on shared `FullscreenWindow layout="scene"`
  -- centred below top bar/banner, one scroll with a more-below cue.
- Public pages (T-0519 `392619bc`, T-0526): Codex leaders once per faction (Obsidian
  included), spaced voice labels, lore contrast fixed; lobby rows count bots as filled.
- Audits (T-0523 `45dc83ce`/`8085d93f`, T-0524 `a8472157`): `e2e:shell` 6/6, 0 findings,
  window sweep gains a `centred` check; `docs/audit/2026-12-14/SHELL_REVIEW.md` covers
  menu/lobby/codex/scenes at 1366/1920 (SH/SC/AG lists).
- Designers and reviewers ran on Muse Ember this session (user decision 2026-12-14).
- Restart needed: backend restart before manual play (T-0510, T-0511, T-0512, T-0513).
- Next: director menu ticket + scene-shell migrations from SHELL_REVIEW (SC-01 banner
  narrow column, SC-17/18 hidden windows under production); T-0521 in progress, then
  T-0504 and T-0257 with the CPU alone. Milty draft is next block (user decision).

## Block 82 (2026-12-14): T-0504 regressions, official lore restored, battle lore

- Orchestrator loop (T-0542): Muse Ember builders, designer and reviewer; the reviewer
  brief names save/load, backend restart and StrictMode cases; every designer ticket
  closes only after an Opus screenshot check (`.opencode/agents/orchestrator.md`, user grant).
- Official lore restored (T-0559): Rout, Uprising, War Effort, Crisis, Puppets on a String,
  Researched, Absol Nanoforge, Illusion and Phantasm read the asset text again; Nekro, Bastion,
  Crimson, Deepwrought and Ral Nel lore fixed to the asset; Letnev and Hacan show the current lore.
- Chronicle epithets (T-0560): "The Arborec, children of the Symphony, took Jord" - an
  epithet placeholder closes its own comma before a word; bare names never get one (42 templates).
- Assail vs neutral (T-0556): AFB, combat, Space Cannon and Bombardment against neutral units
  no longer crash with Obsidian/Firmament in the game; Assail only applies between real players.
  Found on replay: Tarrock's prediction offer crashes with `ref kind 'player'` (T-0552) - to ticket.
- Battle lore (T-0561): a Skilled Retreat draw reads as a withdrawal in the battle summary,
  system battle history and Chronicle (new `battle_retreat` Activity fact); ground texts that
  only fit an attacker win moved to attacker pools; the mutual-destruction feat skips withdrawals.
- Held-play release (T-0557): a bot or fuzz `held_release` no longer counts as the player being
  back (same as HTTP); `law_token_spend` gets an engine-vs-HTTP parity test. Found on replay:
  an `action_card_play` boosts parity mismatch (pax/mixed seed 16) - to ticket.
- Space Cannon pause (T-0558): a Space Cannon hit that hits a destruction offer (e.g. Metali)
  finishes its step after the answer; while paused no reroll / cancel / fire / pass is offered to
  bots, the wait reason names the decider and Crash Landing still opens after a declined save.
  Panel buttons in that pause -> T-0575. Backend restart needed (new panel field).

## Block 81 (2026-12-14): lobby creator, Milty draft, PAX Discordant Stars tiles and legendaries, lore pass, main menu

- Lobby creator rules (T-0530 `4daab3f1`): Random and Milty lobby types and the Milty draft are written in R44.
- Milty slices (T-0531 `5b5b7226`): balanced slices are generated in tiers, scored, limited as a whole draft, and rerolled from unused tiles.
- Milty draft core (T-0532 `ccad1923`): six seats ban factions and snake-pick factions, slices and positions; bots act legally at once.
- Lobby creator (T-0533 `603c299b`): the host picks Random or Milty and every game setting before opening the lobby; fixed settings lock, editable ones stay in game settings.
- Milty lobby API (T-0534 `44bdb8e8`): the host previews and rerolls slices, accept is validated, and starting a finished draft deals the game with the snake order.
- Milty in the creator (T-0535 `ff3704b3`): faction and slice counts, bans and a slice settings window; the lobby opens and lists only after a successful accept.
- Milty draft in the lobby (T-0536 `34ad780e`): order strip with bans and snake picks, Slices / Factions / Positions tabs, positions picked on the map, live map preview.
- Creator and Milty look (T-0537 `54af95e0`): readable slice chips and seat names, the creator fits one screen at 1366, and start blockers are listed.
- PAX rules (T-0549 `16e0003e`): Discordant Stars tiles d100-d123 and the legendaries Silence, Echo, Tarrock, Prism and Domna enter R67/R60/R44.
- Discordant Stars tiles (T-0550 `18fd5220`): PAX games load the 24 DS map tiles and their 27 planets; the official game never does.
- Silence, Echo and Domna (T-0551 `148934c7`): end-of-turn offers with map picks and Activity entries for the three PAX legendaries.
- Prism and Tarrock (T-0552 `2d23a8e5`): Prism swaps technology by prerequisite count in the Technology overlay; Tarrock predicts an agenda and draws a secret objective on a match.
- Discordant Stars lore (T-0553 `c253415a`): lore for the 24 DS tiles and their 27 planets.
- Lore pass (T-0554 `74b3ecb0`): our card, PAX, Keleres, voice, chronicle and battle texts read less machine-written; official texts untouched.
- Lore check (T-0555 `94c61119`): battle templates read right with one lost unit, chronicle epithets are noun phrases, and DS planet lore is varied.
- Main menu, simpler (T-0538 `4ff86c2e`): no stats row or showcase controls, one rotation timer, and per-faction portrait framing.
- Main menu showcase (T-0539 `cb2e5d97`): every faction portrait sits in a common frame, with quote and caption centred under it.
- Faction preview (T-0540 `376bb58c`): abilities, leaders, lore and voices read in the lobby and the Codex, quote above a centred portrait.
- Lobby faction board (T-0541 `3fa5efc3`): the board scrolls smoothly, with static group headers and portraits that keep their size while loading.
- Main menu transmission, quote block (T-0598 `60255494`): the quote block hugs its content, the title keeps the whole faction name over two lines, and the speaker sits under the author.
- Milty creator prepares first (T-0599 `ac78aace`): preparing a lobby no longer lets a leftover lobby block the first generate, and a preparing lobby stays unlisted and unjoinable until accept.
- Leader portraits (T-0600 `43dee154`): clicking a leader portrait opens its detail card in the lobby and the Codex.
- Main menu transmission, unveil (T-0601 `ec99f25d`): a calm staged unveil with no layout jumps, the block at the screen bottom and portraits flush left.
- Decisions (user 2026-12-14): Milty is 6 players only; starting technology is chosen in-game, not in the lobby draft (future ticket); DS tiles are PAX only, d105 low tier; Prism/Tarrock/Domna/Echo/Silence rulings per R60 60.7; official lore texts untouched.
- Follow-ups: starting-tech choice in-game ticket for the director; T-0555 verdict items (chronicle epithet comma, attacker-only battle pools, annihilation classification — see QUEUE block 82 rows T-0559..T-0561); DS ability names missing in the Activity feed planet entity data; Domna offer cost on big maps ~0.5 s; menu transmission block width at 1280 px; faction portrait PNGs replaced in the working tree by the user and not yet committed.
- Restart backend before manual play (new Milty routes, lobby draft fields, PAX DS tiles, `tarrock_predictions` state field; old saves load).

## Block 84-85 (2026-12-15..16): faction info and briefings, setup/lobby on the scene shell, intro spotlight, production and research on the shell

- Faction info (T-0612 `4499583f`): the faction info payload carries both asset quotes plus the dossier.
- Briefing source (T-0615 `0783a21f`): the briefing Markdown format and its parser, `GET /factions/{id}/briefing`, and a guard on the briefing source.
- Research on the shell (T-0564 `a06733a0`): technology research runs on the scene shell.
- Intro spotlight data (T-0613 `fa8fd13c`): spotlight schedule and data.
- Intro spotlight look (T-0614 `3b2f25c4`): one band per delegation, only the second quote, 13-19 s each, roster cards reopen a band, the end card never overlaps the title, "Emissary Taivra".
- Setup HOME stage (T-0593 `994c292b`): setup web-data HOME stage and its Activity lines.
- Setup window (T-0594 `9fcd6b03`): the setup window fits one screen, `/setup/home`, and legacy mid-setup saves can be skipped by the host.
- Lobby (T-0595 `01defee1`): the lobby drops the starting-technology chooser.
- Feed names (T-0602 `6892f873`): the Activity feed names DS legendary planet abilities.
- Production on the shell (T-0565 `92954186`): production runs on the scene shell with compact unit cards.
- Briefings (T-0616 `69c78e19` `43b6bf64` `d70c1950`): the user rejected the scribe pilot and writes the briefings himself; 30+1 lorem placeholders plus verbatim drafts in `docs/briefing/drafts/`, including Obsidian.
- Briefing window (T-0617 `e347a28e` `52a7d3de`): ds Modal, auto-opens once after the intro for the viewer's faction, with a sheet button; e2e closes it.
- Housekeeping: 12 px font floor green again (T-0621 `1510f101`); the user's lore work committed (`f242f243`); DS portraits (`05332b76`).
- QA: targeted pytest/ruff/mypy/tsc/eslint/vitest green per ticket; e2e 15/15.
- Restart needed: backend restart for manual play (setup routes, `lobby_draft`, briefing route).
- Next: the user reviews with the director (symmetry/no-jump principle for all windows); designer lane T-0566, T-0596, T-0618 paused.
