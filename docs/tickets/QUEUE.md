# Ticket Queue

Finished rows move to `QUEUE_HISTORY.md` when their block closes.

## Road to the base (user decision 2026-12-16) - READ FIRST

User: "do everything that is already ticketed, except the trailer and the animations; do not start new things,
record them; I want a base to build on." This list is the execution order; it overrides older block notes where
they differ. Rows of the table below stay the source of truth for `Owns (files)`.

**Freeze rule - LIFTED (user decision 2026-12-19).** The user lifted the freeze: review findings, NITs and
follow-ups may become tickets directly (director decides the order). The order below still stands for the base;
`## Backlog` stays the parking place for ideas the director has not ticketed yet.

**Designer authority (user decision 2026-12-17).** The designer owns the look of the whole frontend: any CSS,
presentational markup, DS primitive, icon, motion or layout in `frontend/src`, and may fix visual defects outside
its ticket (listed in `## Result`). Limits: no behaviour / flow / request logic, no backend, the z-index order stays
as decided, and files another running ticket owns are off limits. `Owns (files)` of designer rows is a minimum.

**Excluded (parked):** T-0148..T-0152 animations; T-0250, T-0264, T-0278 trailer.
**Blocked on the user:** T-0619, T-0620 (the user writes the briefings from `docs/briefing/drafts/`).

Order (two lanes run in parallel; disjoint files per the table):

| # | Builder / scribe lane | Designer lane (one at a time, user reviews each) |
|---|---|---|
| **DS-0** | **done** - Discordant Stars factions in the Faction Codex (T-0676..T-0682), display only, PAX only; lore for every faction component. Details: QUEUE_HISTORY.md. | - |
| **LORE-1** | **CLOSED (user 2026-12-19).** Official-game lore = the older entries, DS lore = the rewrites (`7091eadd`). `cardLore.ts` and `paxLore.ts` stay user-curated: no ticket edits them without the user asking. Follow-up: T-0724. Details: QUEUE_HISTORY.md. | - |
| 0 | done; details: QUEUE_HISTORY.md | - |
| 1 | done; details: QUEUE_HISTORY.md | - |
| 2 | done; details: QUEUE_HISTORY.md | - |
| 3 | done; details: QUEUE_HISTORY.md | - |
| 4 | done; details: QUEUE_HISTORY.md | - |
| 5 | done; details: QUEUE_HISTORY.md | - |
| 6 | done; details: QUEUE_HISTORY.md | - |
| 7 | done; details: QUEUE_HISTORY.md | - |
| 8 | done; details: QUEUE_HISTORY.md | - |
| 9 | superseded by the 9b surface passes; details: QUEUE_HISTORY.md | - |
| 9a | PAX 1.1 block - done; details: QUEUE_HISTORY.md | - |
| 9b | UI regression block - done; details: QUEUE_HISTORY.md | - |
| 9c | UI scale block - done; details: QUEUE_HISTORY.md | - |
| 10 | T-0574 window sweep - retired from the gate (user decision 2026-12-19); row E comes from the geometric slot test (T-0741) and visual approval run (T-0748), see T-0749 | - |
| **10a** | **T-0574 FIX BLOCK - done** (T-0707..T-0720). Details: QUEUE_HISTORY.md. | Then **T-0721 run 3** (orchestrator, after all of 10a). |
| 11 | T-0257 night audit, gate row D refreshed; its failures become bug tickets and are fixed; gate row A leak - RESOLVED (director 2026-12-19: `find_leaks` minus `ALLOWED` = 0 at `7091eadd`, the "silence" key is gone after the user's lore merge; nothing to fix, the next `gate --write` shows it) | - |
| 12 | Human playtest of one full game (gate row F) by the user; blockers fixed | - |
| 13 | T-0248 online beta - split into T-0831..T-0844 (`docs/plans/online-beta.md`); may run now beside steps 11-12, see Block 98 notes | T-0838, T-0843 |

Base is reached when steps 0-12 are done and `docs/audit/GATE.md` rows A-E are green. **v1 = official content only
(user decision 2026-12-19):** since T-0742 only the official column decides a row; PAX 1.1 is v1.1, the PAX column
and its findings stay informational. Step 10 (window sweep) is retired: row E comes from T-0741 + T-0748 (T-0749).

## Backlog (not scheduled until the base is reached)

One line per idea: date - what - who asked. Promoted to a ticket only after the base.

- 2026-12-22 - **Before the server goes online (T-0842):** in network mode the server must not list or serve
  `assets/extra/sfx/ui_candidates/` (`/static` mount in `app.py`, `ui_candidates` in `/audio/manifest`): it holds
  Sonniss audio that may not be distributed as files (T-0870 review).
- 2026-12-22 - **Before the server goes online (T-0842):** login / register limit per source address (T-0832 limits only
  per nick, so many different nicks from one address are unlimited) - T-0832 reviews, director to ticket.
- 2026-12-23 - **Before the server goes online (T-0842):** `POST /game/new` has no guard for a game in progress (host only), so
  a second request replaces the running game of that table; T-0837 only hides the button - T-0837 Attempt 3, director to ticket.
- 2026-12-23 - **Before the server goes online (T-0842):** the server accepts a seat token of account A sent with the login cookie of
  account B; the browser avoids it since T-0836, only a server check closes it - T-0836 reviews, director to ticket.
- 2026-12-23 - **Before the online beta (blocks T-0844):** at a public table the host account holds two seats, an unnamed seat 1 as
  host and seat 2 as a member, so a real game starts with an empty human seat (backend) - T-0837 Attempt 5, director to ticket.
- 2026-12-23 - A spectator's "Leave" at a public table opens the LAN lobby list instead of `/lobby` - T-0837 Attempt 5, director to ticket.
- 2026-12-23 - **Ticketed as T-0873.** Bug, also on `main` (user): in a payment the planet Ragh is drawn as the promissory note Ragh's Call. Same id `ragh`;
  `describeOption` (`frontend/src/domains/offers/DecisionPickers.tsx`) guesses a component from the bare value and accepts it when the
  label equals the id, although the option is a planet (`meta.planet`). Only the look is wrong, the planet is what gets exhausted, no
  hidden data. Same clash in active sources: planet Emelpar / relic Scepter of Emelpar.
- 2026-12-23 - **Ticketed as T-0874.** Bug, also on `main` (user): after an expedition the Expedition button stays active and its window still lets the
  player pick a slice and a payment. The server refuses a second one (`expedition_block_reason`, R50.1; checked in the user's running
  game: `canPerform: false`), but `TurnControls/{expeditionButton,useTurnActions}.ts` do not know `performed_by`, and
  `ExpeditionModal.tsx` disables only the last button.
- 2026-12-23 - **Ticketed as T-0873.** Bug, also on `main`: a card whose window passed with the last step (e.g. Blitz during Build; `hold_seq` from
  `src/core/hold_rewind.py:174`, RULES 53.7) is offered in the Decisions column as "Window open now", and Play there answers 422,
  because `frontend/src/domains/offers/AbilityPrompts.tsx:353` opens the form without `seq`; from the hand it works. Decide: pass
  `seq` and say that the window has just passed, or offer such cards in the hand only - T-0867 Round 3, director to ticket.
- 2026-12-23 - Offers in the Decisions column follow the server's order, so a required one can wait behind optional ones
  ("+3 more"); should required ones come first? - T-0867 Round 2, director to decide with the user.
- 2026-12-19 - "Start from a situation" dev menu (space combat vs faction X, agenda Y, card Z in hand) built on
  God-Mode, to test rare cards in 30 s - director proposal, after the first full game.
- 2026-12-19 - Player conveniences to verify then ticket: "your turn" notification (sound / tab title) in network
  games, bot takes a disconnected seat and gives it back, hotkeys (end turn, pass, hand), "why can't I play this"
  reason on a greyed card, one-click "resume last game" - director proposal, after the first full game.
- 2026-12-17 - Discordant Stars factions playable in PAX (rules + hooks for the 34 factions, with the Blue Reverie DS
  reworks; DS action cards and relics decided then); the Codex block DS-0 only displays them - user.

Cleared 2026-12-19 (director, verified by explore runs): engine suite red, `/relic/use` unmapped, `systems.ts`
mirror, `phase_next` fuzz gap and `VariantStageOneCard` were already fixed (T-0698..T-0701, T-0672); the rest is
ticketed as T-0761..T-0767.

## Active Queue

**Next block (user with the director, 2026-12-23, evening; decisions 72-94 in `docs/plans/ui-refactor.md`).** The pause after T-0867 ends when the
user tells the orchestrator to start. Order:
0. Builder: T-0879 first, it breaks the user's current game.
   T-0874 may run beside it.
1. Builder: after T-0879 is committed, T-0875 and T-0881 (disjoint, may run together; T-0881 also needs T-0874), then T-0876 alone in `frontend/src` (it touches nearly every folder).
2. Designer, after T-0876 is committed and `main` is merged into `ui-refactor`: T-0877, then T-0866, T-0878, T-0880, T-0882, T-0838. The user judges each in the
   running game before tests and reviews. No other frontend ticket runs beside a designer ticket on the same files.
3. T-0840 (builder) after T-0876, both edit `describeActivity.tsx`; then T-0841, T-0843, T-0844 as before. T-0841 and T-0838 both edit `LobbyPage.tsx`: one after the other.
T-0875, T-0879 and T-0881 need a backend restart. The order list below is history.
**Models for this whole block (confirmed by the user 2026-12-23):** builder `claude-agent/opus#medium` (Opus 5.6), both reviews
`opencode-go/muse-ember-1.1#high`, designer `claude-agent/opus#high`. Pass `model` in every call: the defaults in `.opencode/agents/` still name other models.

**Order now (user with the director, 2026-12-23):**
1. Commit the director's docs on `main` (this file, `docs/plans/ui-refactor.md`, `docs/handoff/ACTIVE.md`, T-0836, T-0854, T-0872) apart from
   the uncommitted T-0836 code.
2. Two lanes at once. Designer: T-0867 round 2 (steps 5 and 6) in `..\pax-game-screen-proto`; read the ticket copy **there**, the one on
   `main` has no round 2. Builder on `main`: T-0836 (built by Opus) and T-0872 (disjoint files).
3. When T-0872 is committed, merge `main` into `ui-refactor` before the last shots, so the user judges the screen with the repaired help
   bubbles. The worktree is uncommitted: no reset, clean, stash or branch switch; if the merge would touch a changed file, stop.
4. The user judges T-0867 again. After the yes: its step 7, full QA, reviews, commit, merge; then T-0866, then a pause in UI work.
5. Builder lane after T-0836: T-0837, T-0839, T-0842, T-0840, T-0841; then T-0838, T-0843 (designer) and T-0844.

The start list below is history: steps 1-4 up to T-0869 are done.

**UI refactor start (director 2026-12-22), in this order:**
1. Close T-0863.
2. Commit the director's changes separately from it: `BottomHandDock.module.css`, `BottomHandDock.test.tsx`,
   `HandCard.test.tsx` (whole card backs restored; tsc, eslint and vitest were green), then `docs/plans/ref/`,
   `docs/plans/{ui-refactor,trades-rework}.md`, `docs/UI_DECISIONS.md`, `docs/tickets/` and `.opencode/agents/`.
3. In `..\pax-game-screen-proto` create branch `ui-refactor` from `main` (keep `prototype/game-screen`).
4. T-0869 (art direction, branch `prototype/art-direction`) in that worktree, T-0864 on `main`. Stop the UI lane until the
   user has picked a style; then T-0867 on `ui-refactor`. Older open rows (online beta T-0832..T-0844, T-0830) keep their
   order and may use the builder lane on `main` when their files are free.

**Swap (user decision 2026-12-23, replaces the paragraph below for every ticket dispatched from now on, T-0840 included):**
builder tickets are built by `claude-agent/opus#medium`; both reviews (`reviewer`, `ponytail-reviewer`) run on
`opencode-go/muse-ember-1.1#high`; designer tickets stay on `claude-agent/opus#high` and get the same Muse reviews, T-0867 first.
T-0839 and T-0842: Muse Ember's unfinished drafts were handed to Opus on 2026-12-23, Muse reviews them too. Muse may meet its own lines there,
so the orchestrator reads both diffs in full.
Trial of Muse as a reviewer: the orchestrator reads the risky hunks of each diff before opening the Muse verdict, then writes into the
ticket's `## Result` what Muse missed and what it reported wrongly. A missed real defect is reported to the user.

**Builder models (user decision 2026-12-22):** T-0864, T-0834 and T-0840 (turn engine, several tables, seat takeover) are
built by `opencode-go/deepseek-v4.1-flash#high` and reviewed by `opencode-go/muse-ember-1.1#high` (both reviews), so no
model reviews its own code. T-0836 is finished by `claude-agent/opus#high` with DeepSeek reviews (user decision 2026-12-23).
Every other builder ticket stays on Muse Ember with DeepSeek reviews.

| Ticket | Owner | Depends on | Owns (files) | Status |
|---|---|---|---|---|
| T-0257 overnight: fuzz corpus ONCE (`--corpus --jobs 8`) + greedy full games to 10 VP (PAX, 3/4p, rotation) | orchestrator | T-0288, T-0289, T-0292, T-0293, T-0294 and its window-fix follow-ups committed (user decision 2026-12-09; corpus 31/31 OK already); then T-0447 (Custodia fix), T-0459 and T-0345; then the block 78 fixes T-0484..T-0502 committed (user decision 2026-12-13); then block 79 T-0503..T-0522 committed (director 2026-12-14); then T-0556 (R1) committed, ideally T-0557/T-0558 too; scope 3p + 4p only, no 6p (user decision 2026-12-14). Re-planned by the director 2026-12-14 (night plan in the ticket: old dumps -> corpus -> greedy 3p/4p -> fresh seeds, ~5 h); T-0558 done; now waits for T-0576 + T-0577 (replay bugs, user decision 2026-12-14) and runs after the block 84 night lanes + T-0574 (director 2026-12-14, see Block 84 notes); never together with T-0574 or another pytest/e2e run; **also waits for the block 95 hot-spot audit fixes (T-0768..T-0774 and the wave 1 tickets) committed - director 2026-12-19, `docs/plans/hotspot-audit.md`** | runs only (`fuzz_reports/**`, `+docs/audit/2026-12-15/NIGHT_RUN.md`, `docs/audit/GATE.md`) | done (2026-12-20 run, report `docs/audit/2026-12-20/NIGHT_RUN.md`; gate row D still RED: 4p greedy stall N'orr Supremacy / Dame Briar + 3 un-finished old dumps - director tickets them) |
| T-0829 bot offer answers also try multi-select picks (N'orr Supremacy skip; fixes the 4p seed 201 stall, gate row D) - **run first** | builder | - ; pytest never alongside an arena run | `src/engine/legal_tactical.py`, `tests/engine/test_fuzz_probes.py`, `tests/engine/test_legal_choices.py`, `docs/bot/PLAN.md` | done (known limit: two dependent plain multis are not cross-combined, e.g. Discretionary Spending non-first tech + skip) |
| T-0830 gate row D refresh: archive 3 fixed dumps, re-run official 4p seed 201, wider 3p/4p sweep, gate --write | orchestrator | T-0829 committed (step 1 archive may run at once); CPU alone, never with pytest/e2e | `fuzz_reports/**` (runs only), `+docs/audit/2026-12-20/ROW_D_RERUN.md`, `docs/audit/GATE.md` | open (steps 1, 2, 4, 5 done 2026-12-21: seed 201 4p re-run 4/4 valid, 0 rejected offers, row D GREEN; step 3 wider sweep not run yet) |
| T-0821 Activity fact types and actions become closed Literal vocabularies (architecture phase 01, `docs/plans/architecture-deepening.md`) | builder | - ; pytest never alongside T-0257 | `src/core/activity.py`, `src/api/saves.py`, `src/api/state_service.py`, `tests/test_activity.py`, `tests/test_activity_contract.py`, `tests/test_activity_feed_cache.py` (+ `tests/test_save_story.py` legacy row) | done (NITs: `test_http_audit.py` spies on `model_validate_json` not `from_stored`; live-feed reader does not catch a corrupt row) |
| T-0822 Python-to-TS contract generator for the Activity vocabularies + staleness guard | builder | T-0821 | `+scripts/gen_frontend_contracts.py`, `+frontend/src/entities/data/activity.gen.ts`, `+tests/test_frontend_contracts_sync.py` | done |
| T-0823 Activity renderer uses generated vocabularies, exhaustive, visible fallback for unknown facts | builder | T-0822 | `frontend/src/api/boardQueries.ts`, `frontend/src/domains/game-shell/components/ActivityPanel/**`, `+describeActivity.vocabulary.test.tsx` (+ tsc fallout allowed by orchestrator 2026-12-21: `frontend/src/shared/audio/{voiceCues.ts,audio.test.ts}`, `frontend/src/domains/game-shell/components/KeyMoments/{bastionFx,crimsonFx,firmamentFx,heroBattleFx,naazNaaluHeroFx,ralnelFx,roundEndPurge}.test.ts`, `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.{blocking,weld}.test.tsx`, `frontend/src/domains/map/components/layers/{ActionLabelLayer,pws2Supernova}.test.tsx`, `frontend/src/state/liveMoveReplay.test.ts`) | done (the "trade opened with me" transmission cue now fires on `transaction.opened`) |
| T-0824 rulings check: 4 reaction cards whose coded timing differs from the card text (Emergency Repairs official; Salvage, Bribery, Confusing Legal Text PAX) - phase 09 | rulings | - ; run **before** T-0257 tonight (docs only, light QA) | `+docs/audit/2026-12-20/TIMING_OVERRIDES.md`, `docs/rules/R54.md` | done (all four: code right; `ruling=`/`reason=` values for T-0825 in the audit file) |
| T-0825 timing overrides differing from text carry reason + ruling id, runtime guard | builder | T-0824 (code-wrong verdicts get their own fix ticket first) | `src/core/reaction_cards.py`, `src/core/hooks/reactions_combat.py`, `src/core/hooks/reactions_agenda.py`, `+tests/test_reaction_overrides.py` | done (runtime guard checks only the bound content set; pytest covers both) |
| T-0826 component-id tables pinned to the catalog + AST ratchet | builder | - (tests only; parallel with T-0821 allowed) | `+tests/test_component_id_tables.py` | done (blind spots documented in the test docstring: concat/starred/dict, class-level constants) |
| T-0827 component text pins (`text_pins.py`, seeded pins file, CLI) | builder | - (parallel with T-0821 allowed) | `+src/audit/text_pins.py`, `+docs/audit/text_pins.json`, `+tests/test_text_pins.py` (+ `src/audit/text_vs_code.py` `entry_for`) | done (34 PAX components seeded unverified; leaders / abilities / techs / units / factions not pinned - director follow-up) |
| T-0828 compliance sweep + gate row B report unverified / text-changed components; GATE.md regenerated | builder | T-0827 | `src/audit/compliance_sweep.py`, `src/audit/gate.py`, `tests/test_compliance_sweep.py`, `tests/test_gate.py`, `docs/audit/GATE.md` | done (row B official GREEN, PAX 33 unverified informational; NITs: invalid-UTF-8 pins file still aborts, positional `get_args(PinKind)` unpack) |
| T-0831 public mode: a request through a tunnel on loopback is never the host | builder | - (first of Block 98; nothing goes online before it) | `src/api/app.py`, `src/api/__main__.py`, `+tests/test_public_mode.py` (+ `src/api/seats.py`: public mode keeps network on) | done (follow-up for T-0837: `/network/me` reports `public`, hide the Close lobby button in public mode) |
| T-0832 accounts + invite links backend (scrypt, session cookie, admin tools, `create-admin` CLI) | builder | T-0831 (same `app.py`) | `+src/api/accounts.py`, `+src/api/routers/accounts.py`, `src/api/app.py`, `src/api/actor.py`, `src/api/seats.py` (Identity fields), `+tests/test_accounts.py`, `+tests/test_accounts_api.py` (+ `src/api/routers/network.py` account / admin fields, `tests/setup_helpers.py` Clock) | done (blocking an account closes its live seat only from T-0835 on; per-source login throttling not built) |
| T-0833 core process-globals per task (bound registry, unit-sources cache, board graph provider, trigger depth) | builder | - (parallel with T-0831 / T-0832 / T-0829); full backend suite, never alongside an arena run | `src/core/rules_hooks.py`, `src/core/board_graph.py`, `src/core/triggers.py`, `src/api/context.py`, `+tests/test_table_isolation_core.py` (+ explicit binds in `bot_runner.py`, `app.py` middleware, `engine/compute.py`, `engine/simulate.py`; ~40 tests migrated off `board_graph._PROVIDER`) | done |
| T-0834 table registry: several tables in one server, per-table context, WebSocket, bot runner | builder | T-0832, T-0833 | `+src/api/tables.py`, `src/api/context.py`, `src/api/app.py`, `src/api/bot_runner.py`, `src/api/__main__.py`, `+tests/test_tables.py` (+ `src/api/{connection_manager,bug_reports}.py`, `tests/test_bug_report.py`) | done (user decision 2026-12-22: retry of a timed-out close and close-handle cleanup carried over to T-0835) |
| T-0835 lobby API: tables create / list / join / leave, public / private, table host hand-over, lobby chat, online list | builder | T-0834 | `src/api/accounts.py`, `+src/api/routers/tables.py`, `src/api/tables.py`, `+tests/test_tables_api.py` | done (user decision 2026-12-22: two rare findings carried over to T-0871; backend restart needed) |
| T-0836 frontend plumbing: account session, table id on requests + WebSocket, API hooks | builder | T-0835 | `frontend/src/api/actorIdentity.ts` (+ test), `+frontend/src/domains/account/accountApi.ts`, `+frontend/src/domains/account/tablesApi.ts` (+ tests), `frontend/src/domains/network/useBackendPush.ts` (+ test) (+ `src/api/routers/tables.py`, `tests/test_tables_api.py`) | done (join answer carries `account_id`; backend restart needed) |
| T-0871 lobby leftovers from the T-0835 review: expired spectator frees the slot, blocking a player during a table close always sticks | builder | T-0835 | `src/api/seats.py`, `src/api/tables.py`, `src/api/routers/tables.py`, `tests/test_tables_api.py` (+ `src/api/{app,accounts,connection_manager}.py`) | done (backend restart needed; known limit: a password reset on an already closed table leaves its seat in the save) |
| T-0837 login / invite registration / lobby screens - logic on DS primitives | builder | T-0836, T-0871 | `+frontend/src/pages/{LoginPage,InvitePage,LobbyPage}.tsx` (+ tests), `frontend/src/domains/account/**`, `frontend/src/main.tsx`, `frontend/src/pages/MainMenu.tsx` | done (built by Opus; every signed-out member of a waiting public table is asked to sign in; backend restart needed; host double seat and spectator Leave recorded for the director) |
| T-0839 admin screens (invites, accounts, close tables) | builder | T-0837 | `+frontend/src/domains/account/AdminPanel.tsx` (+ test), `frontend/src/pages/LobbyPage.tsx`, admin hooks in `accountApi.ts` | done (built by Opus from a Muse draft, reviewed by Muse; not seen in a browser yet, look in T-0838) |
| T-0838 login / invite / lobby look (designer) | designer | T-0837, T-0839, T-0882 (takes over its look); one designer at a time | `frontend/src/pages/{LoginPage,InvitePage,LobbyPage}.*`, `frontend/src/domains/account/**` (look only) + designer authority | open |
| T-0840 bot covers a seat disconnected for 2 min, hands it back at once (R65 entry first) | builder | T-0834, T-0835, T-0821, T-0823 (Activity files); T-0867 merged (both edit `describeActivity.tsx`) | `docs/rules/R65.md`, `src/core/bot_seat.py`, `+src/api/seat_takeover.py`, `src/api/connection_manager.py`, `src/api/app.py`, `src/api/bot_runner.py`, `src/core/activity.py`, `describeActivity.tsx`, `+tests/test_seat_takeover.py`, `tests/test_activity.py` | open |
| T-0841 finished-games history (server-written) + lobby panel | builder | T-0835, T-0837, T-0840 | `src/api/accounts.py`, `+src/api/game_records.py`, `+src/api/routers/records.py`, `src/api/tables.py`, `+tests/test_game_records.py`, `+frontend/src/domains/account/HistoryPanel.tsx` (+ test), `frontend/src/pages/LobbyPage.tsx` | open |
| T-0842 one-command online hosting behind Tailscale Funnel + setup wizard + `docs/ONLINE_HOSTING.md` | builder | T-0831, T-0832, T-0835, T-0837 | `+scripts/serve_public.ps1`, `+scripts/setup_online_wizard.sh`, `+docs/ONLINE_HOSTING.md`, `+tests/test_serve_public.py`, `AGENTS.md` (one line, git-ignored) | done (never run with real Tailscale: the user runs the wizard and checks on a phone) |
| T-0843 static landing page (`landing/`, Cloudflare Pages, no FFG art) | designer | T-0842, T-0867 accepted (uses the style picked in T-0869); one designer at a time | `+landing/**`, `docs/ONLINE_HOSTING.md` (Landing section) | done (accepted by the user; game address, hours and trailer are empty until the user fills them in) |
| T-0844 online beta end-to-end (two browsers, invite -> table -> game -> bot cover) | builder | T-0838, T-0839, T-0840; never with another e2e or CPU-heavy run | `scripts/e2e_server.py`, `frontend/e2e/fixtures.ts`, `+frontend/e2e/online-beta.e2e.ts` | open |
| T-0845 interface sounds synthesized (WebAudio recipes), quiet hover on every clickable, cancel-label rule (`docs/plans/ui-sound-and-dock.md`, Block 99) | builder | - (parallel with T-0847) | `+frontend/src/shared/audio/uiSynthRecipes.ts`, `+frontend/src/shared/audio/uiSynth.ts`, `frontend/src/shared/audio/{uiSounds.ts,audioEngine.ts,audioSettings.ts,audio.test.ts}` | done |
| T-0846 `/dev/sounds`: every sound, play, live UI recipe sliders, copy recipe | builder | T-0845 | `+frontend/src/pages/DevSoundsPage.tsx` (+ test), `frontend/src/main.tsx`, `frontend/src/pages/DevIndexPage.tsx` (+ test), `frontend/src/domains/battle/battleSound.ts` | done |
| T-0847 hand dock always centred, Filter removed, `timingWord` helper | builder | - (parallel with T-0845) | `frontend/src/domains/game-shell/components/BottomHandDock/{BottomHandDock.tsx,BottomHandDock.module.css,BottomHandDock.test.tsx,HandCard.tsx}`, `+.../BottomHandDock/cardTiming.ts` (+ test), `frontend/src/domains/game-shell/components/TurnControls/cardZoneLayering.test.ts`, `docs/UI_DECISIONS.md` (d) | done |
| T-0848 bare hand card: name strip + timing pill, no tile box (designer) | designer | T-0847; one designer at a time (before or after T-0849, not together: both touch `BottomHandDock.module.css`) | `HandCard.tsx`, `BottomHandDock.module.css` (card rules), BottomHandDock / PlayerTab tests (selectors) + designer authority | done (user decision: 2026-12-01 card look restored, smaller, uniform) |
| T-0849 strategy card zone + turn panel permanently in the left column (designer) | designer | T-0847; one designer at a time; slot sweep never with another e2e / CPU-heavy run | `frontend/src/styles/windowSlots.css` (+ test), `TurnControls.{tsx,module.css}`, HUD metric consumers (`BottomHandDock.module.css` dock clear, `HoldControls.module.css`, `StrategyPrompt.module.css`, `CapacityModal.module.css`), `cardZoneLayering.test.ts`, `TableRoll.layout.test.ts`, `strategy/cards/layout.test.ts`, `shared/layout/windowSlots*`, chat slot if moved, `docs/UI_DECISIONS.md` (e) | done |
| T-0850 main menu PAX description test follows the user's new text; PAX stays off by default | builder | - | `frontend/src/pages/MainMenu.tsx` (punctuation), `frontend/src/pages/MainMenu.test.tsx` | done |
| T-0851 UI sound candidates pipeline: fetch 4 CC0 sources, ffmpeg levelling, manifest `ui_candidates`, old Kenney UI files out (`docs/plans/ui-sound-samples.md`, Block 100) | builder | - (parallel with T-0848 / T-0849 and the online block; needs network + ffmpeg) | `+scripts/ui_sounds.py`, `+frontend/src/shared/audio/uiSoundLevels.json`, `src/api/routers/audio.py`, `tests/test_audio.py`, `+tests/test_ui_sounds_script.py`, `.gitignore`, `assets/extra/sfx/ui/**` (removal) | done (kenney-ui-audio 52 candidates; SFXMint needs a key or manual ZIP) |
| T-0852 interface sounds play files (variants, synth fallback), DEV audition store, UI trim 0.35 | builder | T-0851 | `frontend/src/shared/audio/{uiSounds.ts,audioManifest.ts,audioSettings.ts,audio.test.ts}`, `+frontend/src/shared/audio/uiSoundFiles.ts` (+ test fallout in stale `uiUrl` mocks) | done |
| T-0853 `/dev/sounds` Candidates section: audition, assign to roles, Copy mapping | builder | T-0852 | `frontend/src/pages/DevSoundsPage.{tsx,module.css,test.tsx}` | done |
| T-0856 dock Techs tab back to its pre-T-0848 tile look, slightly larger (user report) | designer | T-0849 (one designer at a time; both edit `BottomHandDock.module.css`) | `BottomHandDock.module.css` (tech rules), `HandCard.test.tsx`, `BottomHandDock.test.tsx` | done |
| T-0855 `/dev/sounds` Battle and map Play buttons silent (user report) | builder | - (before T-0853: both edit `DevSoundsPage.tsx`) | `frontend/src/pages/DevSoundsPage.{tsx,test.tsx}`, `frontend/src/domains/battle/battleSound.ts` (only if root cause) | done |
| T-0854 import the user's chosen sounds + commit | orchestrator | a new sound direction agreed between the user and the director | `+docs/plans/ui-sound-mapping.json`, `assets/extra/sfx/ui/**` | blocked (parked by the user 2026-12-23: C1 / C2 / C3 rejected, current sounds stay) |
| T-0857 simple tactical invasion: land in the action panel, straight to exploration, no fullscreen scene (user report 2026-12-21, R40:37) | builder | - (parallel with the designer lane) | `frontend/src/domains/invasion/{InvasionOverlay.tsx,InvasionOverlay.test.tsx,InvasionPanelBody.tsx,InvasionPanelBody.test.tsx}`, `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.{tsx,test.tsx}`, `docs/UI_DECISIONS.md` | done |
| T-0858 strategy card drag grip as wide as the card (user report) | designer | - (designer lane, one at a time; user reviews each) | `frontend/src/domains/game-shell/components/TurnControls/**` | done |
| T-0859 hand dock ~15% lower (tray ~150 px) + card tag line in the game's label font (user report) | designer | T-0858 (one designer at a time) | `frontend/src/domains/game-shell/components/BottomHandDock/**` | done |
| T-0860 faction emblem above VP centred in the player deck row (user report) | designer | T-0859 (one designer at a time) | `frontend/src/domains/player/components/deck/**` | done |
| T-0861 strategy phase overlay centred on the screen (user report) | designer | T-0860 (one designer at a time) | `frontend/src/domains/game-shell/components/StrategyCardTable/**` | done |
| **Block 101 (user 2026-12-21: full authority to the director; bigger tickets; UI decided by prototype) - run first** | | | | |
| T-0862 map-pick pack: quick landing by map click (+1 per click), Hope's End / Minister / Emelpar / Domna on the map, Warfare activation confirm | builder | - | `frontend/src/domains/invasion/{InvasionPanelBody.tsx,InvasionPanelBody.test.tsx}`, `src/core/hooks/planets_legendary.py`, `src/core/hooks/agendas_pax_2.py`, `tests/test_legendary_planets.py`, `tests/test_pax_agendas_2.py`, `+tests/test_option_map_refs.py`, `frontend/src/domains/offers/optionKinds.test.ts`, `frontend/src/domains/strategy/cards/Warfare.tsx`, `frontend/src/domains/map/components/ActivationConfirm.{tsx,test.tsx}`, `frontend/src/state/appStore.ts`, `docs/UI_DECISIONS.md` (+ `src/engine/legal_tactical.py` dependent-choice variants, `DecisionFields.tsx` map handover, `Warfare.test.tsx`, tutorial `invasion.ts`, two migrated flow tests) | done (old combined Emelpar `target` / Domna `move` answers accepted only at effect level, not via `/offers/accept`) |
| T-0863 end-of-turn window right after the last action / pass, turn hands over by itself when it closes (director decisions 1-7 in the ticket) | builder | - (parallel with T-0862; full backend suite incl. `tests/engine`, never alongside an arena run) | `docs/rules/{R31,R54,R60,R50}.md`, `tests/rulings_status.json`, `src/core/turn_flow.py`, `src/core/triggers.py`, `src/core/expeditions.py`, `src/core/cooperative.py`, `src/engine/**` (window answers only), `+tests/test_end_of_turn_window.py`, `frontend/src/domains/game-shell/components/TurnControls/{TurnControls.tsx,expeditionButton.ts}`, `GameStatePanel.tsx` (+ `src/core/{activity,game_state,step_settle}.py`, `src/api/web_players.py`, `frontend/src/domains/tutorial/coachHint.ts`) | done (full suite 12432 passed; two panels, one button rule) |
| T-0864 trades logic: both columns editable, requests from the partner's note catalogue, promises -> debt tokens (kinds), public stamp leak fixed (`docs/plans/trades-rework.md`) | builder | T-0863 committed (both touch `R47`/turn rules and run the full suite) | `docs/rules/R47.md`, `src/core/{transaction,transaction_table,debt,game_state}.py`, `src/api/routers/transactions.py`, `src/api/schemas/cards.py`, `src/api/web_game.py`, `src/engine/{legal_social,actions_social}.py`, `tests/test_transaction*.py`, `tests/test_trade_deal.py`, debt tests, `frontend/src/api/useBoardEditor.ts`, `frontend/src/domains/game-shell/components/TurnControls/{TradingTable,TransactionModal,transactionItems}.tsx` (+ tests) | done (12504 passed; backend restart needed) |
| T-0865 game screen prototype: 3 whole-screen variants at 2560x1440 behind `?variant=`, Trades mock (designer) | designer | - (works on branch `prototype/game-screen`, parallel with all builder rows) | branch `prototype/game-screen` only | done (`816334fa` on `prototype/game-screen`; A Inbox / B Bridge / C Orbit; waits for the user's pick for T-0866) |
| T-0869 art direction prototype: three visual styles in the running game, the user picks (UI refactor step 0) | designer | T-0863 closed, start steps above done | branch `prototype/art-direction` only | done (`a315f72d` on `prototype/art-direction`; the user accepted style D after round 3) |
| T-0867 game screen in style D: top bar, players, activity, action wheel, strategy fan, shared window colours (UI refactor step 1, absorbs T-0868) - **next in the designer lane** | designer | T-0869 done; may run beside T-0871, T-0836, T-0837 | `frontend/src/**` (look and screen structure) except `pages/MainMenu.tsx`, `main.tsx`, `domains/account/**`, `api/actorIdentity.ts`, `domains/network/useBackendPush.ts`, the files of T-0872 and the transaction files of T-0866; `frontend/e2e/**` selectors and constants, `frontend/src/ds/STYLE.md`, `docs/UI_DECISIONS.md` (c)-(e), (j) | done (accepted by the user, merged into `main` 2026-12-23, `b413e0b1`) |
| T-0872 popovers open at their button at every UI scale; map token info closes when the pointer leaves | builder | - (parallel with T-0836 and T-0867; its e2e never with another e2e run) | `frontend/src/ds/overlays.tsx`, `frontend/src/ds/forms.tsx`, `frontend/src/shared/ui/SmoothPopover.tsx`, `frontend/src/domains/map/components/Token.{tsx,test.tsx}`, `+frontend/e2e/popover-scale.e2e.ts` | done |
| T-0873 planet Ragh drawn as a planet in a payment; a card whose window just passed (Blitz) plays from the Decisions panel | builder | - (parallel with T-0837 and T-0867) | `frontend/src/domains/offers/{DecisionPickers,HandReactionPrompts,AbilityPrompts}.tsx` (+ tests), `BottomHandDock/{reactionReady.ts,reactionPlayables.test.ts}` | done |
| T-0874 after an expedition the Expedition button and window are closed until the next turn | builder | T-0867 merged | `TurnControls/{useTurnActions,expeditionButton}.ts` (+ tests), `frontend/src/domains/thunders-edge/ExpeditionModal.tsx`, `+ExpeditionModal.test.tsx` | done (no look in a running game yet; disabled chips in the window have no own look - director) |
| T-0879 Fly sends the ships it names; a drop goes straight into the flight plan - **run first** | builder | - (parallel with T-0874) | `frontend/src/domains/movement/**`, `frontend/src/domains/map/components/hooks/useUnitDrag*`, `frontend/src/state/appStore.ts`, `TacticalActionWindow/{TacticalActionPanel.tsx,tacticalSteps*,TacticalActionWindow.test.tsx}`, `src/api/web_game.py`, `src/core/tactical.py`, `frontend/src/domains/tutorial/{coachHint,tourSteps}.ts`, `frontend/src/domains/tutorial/guides/tacticalAction.ts`, `docs/UI_DECISIONS.md`, `+frontend/e2e/move-ships.e2e.ts`, `frontend/e2e/audit/monkey.playtest.ts` | done (backend restart needed) |
| T-0875 new screen fix pack: activate hint, planet glow in a quick landing, spent legendary ability, planet click / Shift + click, token pile, chat corner, Reactions rim, tutorial bubble, three functions back from the old screen | builder | T-0879 (both edit `tests/test_web_data.py`; parallel with T-0874, T-0881) | `src/api/web_players.py`, `tests/test_web_data.py`, `frontend/src/domains/invasion/InvasionPanelBody*`, `frontend/src/domains/player/components/{PlanetCard,PlanetAbilityCard}/**`, `frontend/src/domains/cards/components/PlanetAbilityDetailsCard/**`, `frontend/src/shared/ui/PlanetCard/**`, `frontend/src/domains/map/components/{SystemDossier/**,FleetTokenStackBase.module.css}`, `GameScreen/{GameScreen.tsx,+ActivatePrompt.tsx,gameScreen.css,Wheel.module.css,MyCard.module.css,TopBar*,Seats*,TableStatus*,ScreenMenu*,Log*}`, `frontend/src/pages/GameMapPage.tsx`, `frontend/src/domains/chat/**`, `frontend/src/domains/tutorial/TutorialTour.tsx` | open |
| T-0881 end of an action and of the turn explain themselves: skipped steps named, effects headed "End of your turn", last button "Finish turn" | builder | T-0874, T-0879 (parallel with T-0875) | `frontend/src/domains/offers/OffersModal*`, `GameScreen/{Wheel.tsx,+Wheel.test.tsx}`, `TurnControls/{useTurnActions.ts,TurnControls*}`, `GameStatePanel*`, `ActivityPanel/describeActivity*`, `src/core/activity.py`, `tests/test_activity.py`, `frontend/src/domains/tutorial/coachHint*` | open |
| T-0876 no icons, emoji or arrows in text, whole game + guard | builder | T-0874, T-0875, T-0879, T-0881; no other frontend ticket beside it | `frontend/src/**` (icons in text only), `src/core/offer_inputs.py`, `src/core/hooks/{card_labels,card_previews}.py`, `src/core/hooks/factions/ralnel.py` + their tests, `+frontend/src/styles/noPictograms.test.ts`, `frontend/src/ds/STYLE.md` | open |
| T-0883 top bar: the best use of the planets is the main number, the maximum beside it (user, 2026-12-23) - before T-0876 | designer | T-0875 committed | `GameScreen/TopBar*` | open |
| T-0877 big scenes with the same hand: battle, invasion, production as a large screen, quick landing window, top bar tokens | designer | T-0875, T-0876 | `frontend/src/domains/{battle,invasion,production}/**` (look and layout), `BottomHandDock/**`, `TacticalActionWindow/**`, `GameScreen/**`, `frontend/src/ds/FullscreenWindow*`, `frontend/e2e/**` selectors, `docs/UI_DECISIONS.md` (a), (h), `frontend/src/ds/STYLE.md` | open |
| T-0882 game setup and game lobby, from Play to the first round, in the style of the main menu | designer | T-0880 | `frontend/src/domains/setup/**` (look; not `GameIntro*`), `frontend/src/domains/network/LobbyBrowser*`, `frontend/src/ds/PageFrame*`, `frontend/e2e/**` selectors, `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md` | open |
| T-0878 technology screen in the new style, same functions, painted backdrop | designer | T-0877, T-0866; backdrop delivered: `assets/extra/tech1.jpeg` | `frontend/src/domains/technology/**` (look) | open |
| T-0880 table panels: Objectives and General joined, Player and Players in the style of the game screen | designer | T-0878 | `frontend/src/domains/objectives/**`, `frontend/src/domains/game-shell/components/{GeneralArea,GeneralTechCatalog/**,PlayersTab,mainTabs}*`, `frontend/src/domains/player/components/PlayerTab/**`, `frontend/src/domains/navigation/mainTabStore.ts`, `frontend/src/pages/GameMapPage.tsx`, `frontend/e2e/**` selectors | open |
| T-0866 transaction rebuilt: partner chosen from portrait cards, give / get table with small real cards, one window over the board (UI refactor step 2) | designer | T-0864 done; T-0867 accepted and merged; T-0877 | `TurnControls/{TransactionModal,TradingTable,transactionItems}*`, `BottomHandDock/HandCard*`, `CouncilWindow.tsx`, `strategy/cards/Trade.tsx`, `offers/TransactionOfferPrompt*`, `frontend/src/domains/cards/**`, `+frontend/e2e/trades.e2e.ts` | open |
| T-0868 action screen (UI refactor step 3) | designer | - | - | done (not built: merged into T-0867, 2026-12-22) |
| T-0870 three ready sound sets (direction C) for interface and battle, switched live on `/dev/sounds` | builder | T-0863 closed; may run beside T-0864 and T-0869 | `scripts/ui_sounds.py`, `tests/{test_ui_sounds_script,test_battle_sounds,test_audio}.py`, `src/api/routers/battle.py` (audio manifest only), `frontend/src/shared/audio/**`, `frontend/src/domains/battle/battleSound.ts` (+ tests), `frontend/src/pages/DevSoundsPage*` | done (waits for the user's pick, then T-0854) |
| T-0721 window sweep run 3 + gate row E | orchestrator | T-0707..T-0720 all done; never with T-0257 | `+docs/audit/2026-12-18/WINDOWS_VERIFY.md`, `docs/audit/gate_manual.json`, `docs/audit/GATE.md`, `fuzz_reports/**` | done (cancelled by the user 2026-12-19, not executed) |
| T-0724 DS lore empty closers trimmed (user sample gate at Step 2) | builder (writer `claude-agent/opus#medium`, reviewer `opencode-go/subq-savant-1.4-free#high`) | T-0723; not while `e2e:windows` runs | `frontend/src/entities/lore/dsCardLore.ts`, `+docs/audit/2026-12-19/DS_CLOSERS.md` | done |
| T-0725 QUEUE.md slimmed, history archived | scribe | T-0723 (both edit `docs/tickets/README.md`); no other session editing `QUEUE.md` | `docs/tickets/QUEUE.md`, `+docs/tickets/QUEUE_HISTORY.md`, `docs/tickets/README.md` (Lifecycle line), `AGENTS.md` (read-first list) | done |
| T-0726 quick check: greedy plays PAX components, evaluation weights see them | builder | Step 1 done; Step 2 after T-0727 + T-0728 committed and the CPU is free (not with T-0721 or T-0257) | `+docs/audit/2026-12-19/GREEDY_PAX.md`, `fuzz_reports/greedy/pax_check/**` (runs only) | done |
| T-0727 greedy explore mode (bot as app tester) | builder | - (code + unit tests any time; Step 5 smoke run only when the CPU is free) | `src/engine/algorithms/greedy.py`, `tests/engine/test_greedy.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`, `fuzz_reports/greedy/explore_smoke/**` | done (`90eac0fb`, `66a78cd9`) |
| T-0728 greedy evaluation: exhausted planets term, forge-positive fragment weight | builder | T-0727 (shares `engine_config.json`, `R65.md`) | `src/engine/evaluate.py`, `tests/test_engine_evaluate.py`, `assets/config/engine_config.json`, `docs/rules/R65.md` | done |
| T-0729 fuzz per-seat policies (greedy / random / catalog at one table, over HTTP) | builder | T-0727 committed | `tests/engine/driver.py`, `tests/engine/fuzz.py`, `+tests/engine/test_fuzz_seats.py`, `fuzz_reports/t0729/**` | done |
| T-0730 fuzz starts from saved mid/late-game snapshots | builder | T-0729 (same files) | `tests/engine/driver.py`, `tests/engine/fuzz.py`, `+tests/engine/test_fuzz_from_saves.py` | done |
| T-0731 fuzz oracles: web-data + save/load must survive a reload; heavy flags split; `phase_next` gap | builder | T-0730 (same files) | `tests/engine/fuzz.py`, `tests/engine/test_fuzz_probes.py` | done |
| T-0732 greedy novelty mode (prefer unseen move signatures) | builder | T-0728 (shares `greedy.py` / config / R65 via T-0727) | `+src/engine/signature.py`, `src/engine/algorithms/greedy.py`, `tests/engine/test_greedy.py`, `+tests/engine/test_signature.py`, `assets/config/engine_config.json`, `docs/rules/R65.md` | done |
| T-0733 novelty fed by fuzz + arena, `--seen-file`, stop when stale | builder | T-0731, T-0732 | `tests/engine/fuzz.py`, `src/arena/match.py`, `src/arena/config.py`, `src/arena/__main__.py`, `tests/engine/test_arena.py`, `+tests/engine/test_fuzz_novelty.py` | done |
| T-0734 API double-submit / concurrent submit tests (findings as strict xfail) | builder | - (any time; disjoint) | `+tests/test_api_double_submit.py` | done |
| T-0735 API schema fuzz (Schemathesis, new dev dependency) | builder | - (any time; disjoint); user may veto the dependency | `pyproject.toml`, `uv.lock`, `+scripts/api_schema_fuzz.py`, `+docs/audit/2026-12-19/API_SCHEMA_FUZZ.md`, `fuzz_reports/api_schema/**` | done |
| T-0736 UI monkey + "must see a control" watchdog with live bots; 5xx fails e2e | builder | T-0727 committed; never with T-0721, T-0257 or another e2e run | `scripts/e2e_server.py`, `frontend/e2e/fixtures.ts`, `+frontend/e2e/audit/monkey.playtest.ts`, `frontend/e2e/audit/playwright.playtest.config.ts`, `fuzz_reports/monkey/**` | done |
| T-0737 full bot test runner (`scripts/full_bot_test.py`, phases, caps, deduped SUMMARY.md) | builder | T-0733, T-0734, T-0735, T-0736 | `+scripts/full_bot_test.py`, `+tests/test_full_bot_test.py`, `fuzz_reports/full/**` | done |
| T-0738 window slots: one named slot per floating window, one position store, legacy keys dropped | builder | - | `+frontend/src/shared/layout/windowSlots.ts`, `+frontend/src/shared/layout/windowSlots.test.ts`, `frontend/src/hooks/useDraggablePanel.ts`, `+frontend/src/hooks/useDraggablePanel.test.ts`, `frontend/src/ds/overlays.tsx`, `frontend/src/ds/overlays.test.tsx`, `frontend/src/shared/ui/DraggablePill.tsx`, the 9 caller files of the ticket's table, `docs/UI_DECISIONS.md` | done |
| T-0739 Settings "Reset window positions" + `/dev/slots` board | builder | T-0738 | `frontend/src/domains/settings/components/SettingsModal.tsx`, `SettingsModal.test.tsx`, `+frontend/src/pages/DevSlotsPage.tsx`, `+frontend/src/pages/DevSlotsPage.test.tsx`, `frontend/src/main.tsx`, `frontend/src/pages/DevIndexPage.tsx`, `DevIndexPage.test.tsx` | done |
| T-0740 default places of the window slots (no overlap out of the box, 4 viewports) | designer | T-0738, T-0739 | window CSS of the slot windows, `+frontend/src/styles/windowSlots.css` (or the designer's one place), placement tests named in the ticket; designer authority for the rest of `frontend/src` except files of running tickets | done |
| T-0741 geometric e2e: slots never overlap / cover bar, banner, dock | builder | T-0740; never with T-0736, T-0257 or another e2e run | `+frontend/e2e/window-slots.e2e.ts`, `docs/UI_DECISIONS.md` | done |
| T-0742 gate counts official only (v1); PAX column informational | builder | - (any time) | `src/audit/gate.py`, `tests/test_gate.py`, `docs/audit/GATE.md`, `AGENTS.md` (gate bullet), `docs/tickets/README.md` (Release gate), `docs/tickets/QUEUE.md` (base line) | done |
| T-0743 PAX choice is one remembered setting, never flips back | builder | - | `frontend/src/domains/setup/**`, `frontend/src/domains/network/setupSync.ts` (+ tests), `frontend/src/pages/StartScreen.tsx`, `frontend/src/pages/MainMenu.tsx` (copy line only), `frontend/src/state/appStore.ts` | done |
| T-0744 main menu shows PAX 1.1 exists and its state above the fold | designer | T-0743; one designer at a time (after T-0740 or before it, not together) | `frontend/src/pages/MainMenu.*`, `frontend/src/shared/ui/PaxDlcTile.*` | done |
| T-0745 playtest mode: live invariants + stall -> auto bug report (server) | builder | - | `src/api/__main__.py`, `+src/api/playtest_watch.py`, `src/api/state_service.py`, `start.ps1`, `+tests/test_playtest_watch.py` | done |
| T-0746 client auto bug report on UI crash / 5xx + error boundary | builder | T-0738 committed (both touch `frontend/src/shared/ui`) | `+frontend/src/domains/bug-report/autoReport.ts` (+ test), `frontend/src/api/fetchJson.ts` (+ test), `+frontend/src/shared/ui/WindowErrorBoundary.tsx` (+ test), mount points in `frontend/src/main.tsx` / shell, toast call | done |
| T-0747 auto report -> strict-xfail regression test in one command | builder | T-0745 | `scripts/bug_case.py`, `tests/bug_cases/**`, `tests/test_bug_report_cases.py` | done |
| T-0748 visual approval baselines per official window kind (`e2e:visual`) | builder | never with T-0736, T-0257, T-0741 or another e2e run; user approves the baselines before commit | `+frontend/e2e/visual/**`, `frontend/package.json` (scripts), `fuzz_reports/visual/**` | done (user approved the 91-window contact sheet 2026-12-20; baselines and saves local-only, git-ignored) |
| T-0749 gate row E from T-0741 + T-0748 summaries | builder | T-0741, T-0742; step 5 (`gate --write`) after T-0748 | `src/audit/gate.py`, `tests/test_gate.py`, `docs/audit/gate_manual.json`, `docs/audit/GATE.md`, `AGENTS.md` (gate bullet), `docs/tickets/QUEUE.md` | done (row E RED today on the pre-existing 1920x1080 `/dev/slots?activity=1` turn-actions covers-hand-dock failure) |
| T-0750 neutral hit assign routes reject a bogus hit group (PAX fuzz seed 83) | builder | - (any time; fuzz replay only when the CPU is free) | `src/api/routers/invasion.py`, `src/api/routers/space_cannon.py`, `tests/rulings_general/test_rulings_fix_neutral.py`, `fuzz_reports/replay_t0750/**` | done |
| T-0751 trading table: one in-flight guard, no side edit on a stale/removed table (monkey 422) | builder | - (frontend unit tests only; no e2e) | `frontend/src/domains/game-shell/components/TurnControls/TransactionModal.tsx`, `TradingTable.tsx`, `+TransactionModal.test.tsx`, `frontend/src/api/useBoardEditor.ts` (four table calls only), `frontend/src/api/boardQueries.ts` (`useTransactionState`), `frontend/src/domains/strategy/cards/Trade.tsx`, `tests/test_transaction.py` | done |
| T-0752 UI_DECISIONS (e) stray edit reverted + slot-guard line; PROGRESS entry for the 2026-12-19 block | scribe | - (any time) | `docs/UI_DECISIONS.md`, `docs/PROGRESS.md` | done |
| T-0753 sustain trace records validated on ingest (4 schema-fuzz 5xx) | builder | - | `src/core/game_state.py`, its test module, the `PUT /state` test module | done |
| T-0754 API input guards: history goto seq, lobby token compare, transactions state stale active | builder | T-0756 committed (both touch `tests/test_transaction.py`) | `src/api/routers/history.py`, `src/api/seats.py`, `src/api/routers/transactions.py`, their test modules | done |
| T-0755 speaker assigns neutral bombard hits on a `planet@neutral` key | builder | T-0750 committed (same files) | `src/api/routers/invasion.py`, `src/api/routers/space_cannon.py`, `tests/rulings_general/test_rulings_fix_neutral.py` | done |
| T-0756 Silver Flame transaction test green (registry bound) | builder | - | `tests/test_transaction.py` | done |
| T-0757 playtest auto report records the breaking request | builder | - | `src/api/app.py`, `src/api/playtest_watch.py`, `scripts/bug_case.py`, `tests/test_playtest_watch.py`, `tests/test_bug_report_cases.py` | done |
| T-0758 arena replay of a replay keeps novelty off | builder | - (not while an arena/fuzz CPU run uses `src/arena`) | `src/arena/config.py`, `src/arena/match.py`, `tests/engine/test_arena.py` | done |
| T-0759 full bot test: runner crash retried on resume, summary counts consistent | builder | before the T-0737 real full run | `scripts/full_bot_test.py`, `tests/test_full_bot_test.py` | done |
| T-0760 chat launcher in the left column slot | designer | T-0741 committed (extends its spec); never with another e2e run | `frontend/src/domains/chat/**`, `frontend/src/styles/windowSlots.css`, `frontend/e2e/window-slots.e2e.ts` (+ dev-only `frontend/src/pages/DevSlotsPage.tsx`) | done - sweep left one pre-existing failure `1920x1080 ?activity=1 turn-actions covers-hand-dock` (not caused by T-0760; needs its own ticket) |
| T-0761 window contact sheets skip shots of saves that failed to load | builder | - | `scripts/window_sheets.py`, its test | done |
| T-0762 replay highlight scrolls into the visible map band | builder | - | `frontend/src/hooks/useScrollToReplayHighlight.ts` (+ test) | done |
| T-0763 fuzz round-trip frequency independent of `--web-data-every` | builder | - (not while a fuzz CPU run is active) | `tests/engine/fuzz.py`, `tests/engine/test_fuzz_probes.py` | done |
| T-0764 nested same-event offer joins the REACTION queue in 54.2 order (+ R54.7(b) citation) | builder | rulings check first (in ticket) | `src/core/triggers.py`, `docs/rules/R54.md`, the triggers test module | done |
| T-0765 deferred strategy secondary edge cases pinned by tests | builder | - | `src/core/strategic_action.py`, `src/core/timing.py`, the strategic-action test module | done |
| T-0766 home setup panel residuals (Winnu cue, 1920 band, status line) | designer | one designer at a time (after or before T-0760, not together) | `frontend/src/domains/setup/HomeSetupPanel.*` | done |
| T-0775 exploration window header belongs to the window (user request 2026-12-19) | designer (`claude-agent/opus#medium`, user decision while Astra is over its limit) | T-0766 (one designer at a time); its baseline in T-0748 is re-shot after | `frontend/src/domains/exploration/ExplorationOverlay.*` (+ designer authority, not files of running tickets) | done (no shots, user 2026-12-20) |
| T-0783 toast fits its content (user request 2026-12-19) | designer (`claude-agent/opus#medium`) | one designer at a time | toast component in `frontend/src/ds` / `shared` | done |
| T-0784 battle window + hand dock side gaps (user request 2026-12-19) | designer (`claude-agent/opus#medium`) | one designer at a time | `frontend/src/domains/combat/**`, hand dock | done |
| T-0785 combat unit hover info in a fixed place (user request 2026-12-19) | designer (`claude-agent/opus#medium`) | T-0784 | `frontend/src/domains/combat/**` | done |
| T-0786 breakthrough announcement readable box (user request 2026-12-19) | designer (`claude-agent/opus#medium`) | one designer at a time | breakthrough announcement component | done |
| T-0787 old test screenshots deleted from local `fuzz_reports/` (images only; rewritten by the user 2026-12-20 - git untouched) | orchestrator | no e2e / fuzz run active | `fuzz_reports/**` (local, git-ignored) | done (23.56 GB -> 0.29 GB) |
| T-0767 Codex exploration tile shows the lore of every copy (Enigmatic Device ed1 + ed2; rewritten 2026-12-20) | builder | - | `frontend/src/domains/cards/model/cardPoolBrowser.ts`, the Codex tile consumer of `flavor`, their tests | done - follow-up: `actionCardPool` and `deckPiles.entriesFromIds` have the same multi-copy lore gap (no ticket yet) |
| T-0768 activity feed backend: legendary ACTION id, no false rider, law-token spender, boost match, Reverse Engineer on empty deck | builder | - | `src/core/activity.py`, `tests/test_activity.py` | done |
| T-0769 activity feed text: capture planet, vote spacing, component / reveal-source names, infantry plural, host toggles | builder | - (fixture-based; T-0768 pins the contract) | `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `CardRevealBanner.tsx`, `describeActivity.*.test.tsx`, `CardRevealBanner.test.tsx` | done |
| T-0770 "no additional votes" is one check (PAX Representative Government vs Blood Pact / Gila / Archon) | builder | - | `src/core/agenda_phase.py`, `src/core/hooks/reactions_agenda.py`, `src/core/hooks/factions/empyrean.py`, `hacan.py`, `keleres.py`, `tests/test_agenda_phase.py`, `tests/factions/test_empyrean.py`, `test_hacan.py`, `test_keleres.py` (+ `src/engine/legal.py`, `+tests/engine/test_legal_no_additional_votes.py`) | done |
| T-0771 agenda phase: WHEN window reset per agenda, block_voter order, dead code, real tie test | builder | T-0770 (same `agenda_phase.py`, `tests/test_agenda_phase.py`) | `src/core/agenda_phase.py`, `src/core/hooks/reactions_stop.py`, `tests/test_agenda_phase.py` | done |
| T-0772 ballot preview counts conditional extra votes | builder | - | `src/api/web_agenda.py`, `tests/rulings_general/test_rulings_agenda_phase.py` (+ agenda/PlayerTab frontend seat counts, `AgendaVoter.extraIfVoting`) | done |
| T-0773 activity feed cost does not grow with history (incremental parse, memoized rows) | builder | - | `src/api/state_service.py`, `+tests/test_activity_feed_cache.py`, `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.tsx`, `ActivityPanel.test.tsx`, `RecentActivity.tsx` | done |
| T-0774 pin the save-load content-set guard and adopt() deep copy (tests only, optional) | builder | - (lowest priority of the block) | `tests/test_game_state.py` | done |
| T-0780 riders resolve only after the agenda's own decisions are answered | builder | T-0771 (same `agenda_phase.py`) | `docs/rules/R51.md`, `src/core/agenda_phase.py`, `src/core/agenda_riders.py`, the decision-answer module named in the ticket, `tests/rulings_general/test_rulings_fix_riders.py` (final: `step_settle.py`, `turn_flow.py`, `engine/legal.py`, `engine/simulate.py` + tests) | done |
| T-0781 Veto / Quash / Political Favor playable on an empty agenda deck (user decision: literal order) | builder | T-0780 (same `agenda_phase.py`, `R51.md`); T-0770 (`reactions_agenda.py`) | `docs/rules/R53.md`, `docs/rules/R51.md`, `src/core/agenda_phase.py`, `src/core/hooks/reactions_agenda.py`, `src/core/hooks/factions/xxcha.py`, `tests/rulings_general/test_rulings_ac_agenda_riders.py`, `tests/factions/test_rulings_xxcha.py`, `tests/test_reactions_agenda.py` | done (user decision 2026-12-20: option B - after one full pass the discard-on-reveal card is opened) |
| T-0782 Predictive Intelligence needs ordinary votes (user decision) | builder | T-0781 (same `agenda_phase.py`) | `docs/rules/R57.md`, `docs/rules/R55.md`, `src/core/agenda_phase.py`, `tests/test_pax_tech_generic_b.py`, `tests/test_pax_gate_notes_relics_agendas.py`, `tests/test_technologies_review.py` (+ `src/engine/legal.py`, `src/api/web_agenda.py`, `tests/rulings_general/test_rulings_agenda_phase.py`, `tests/engine/test_legal_no_additional_votes.py`) | done (frontend follow-up `agendaView.ts`/`VoteStep.tsx` still counts PI alone - see ticket Result, needs its own ticket) |
| T-0800 directed hits count a Sustain Damage use as the hits it cancels (NES stall), `sustain_one` Courageous guard, Hylarim input purity | builder | - (highest priority of wave 1: gate row D area) | `src/core/battle.py`, `tests/test_battle.py`, `tests/factions/test_l1z1x.py`, `tests/factions/test_yin.py` | done |
| T-0801 Raid Formation never blocks hit assignment after its offer is gone | builder | T-0800 (same `battle.py`) | `src/core/battle.py`, `tests/factions/test_argent.py` | done |
| T-0802 stalemate detection counts every die (galvanized, roll-twice) | builder | - | `src/core/battle_stalemate.py`, `tests/factions/test_rulings_nekro.py` | done |
| T-0803 production validation uses the view's blockade and ready planets (planet-ships, off-board planets) | builder | - | `src/core/production.py`, `src/api/routers/production.py`, `tests/test_production.py`, `tests/factions/test_naaz.py` | done |
| T-0804 card-grant units do not eat PRODUCTION; adjacent placements reach production hooks; lean reuses | builder | T-0803 (same `production.py`, `tests/test_production.py`) | `src/core/production.py`, `src/core/tactical.py` (`_DUAL_PRODUCTION` reuse only), `tests/test_production.py`, `tests/factions/test_saar.py` (+ `game_state.py` comment, hooks saar/bastion/crimson/argent/hacan and their tests) | done |
| T-0805 production window prices and limits units like the server | builder | T-0803 (router), T-0804 (`tests/test_production.py`); not with a designer ticket on `frontend/src/domains/production/**` | `src/api/routers/production.py`, `tests/test_production.py`, `frontend/src/domains/production/productionMath.ts`, `ProductionPanelBody.tsx`, their tests, the production view type (+ `tests/test_exploration_api.py` shape) | done |
| T-0806 reaction pause: second window in one step not skipped (Bribery), "More time" moves the bluff close, lean | builder | - | `src/core/reaction_pause.py`, `src/core/reaction_window.py`, `src/core/queued_plays.py`, `src/core/card_hold.py`, `tests/test_reaction_pause.py`, `tests/test_reaction_window.py` | done |
| T-0807 spend objectives count trade goods (Mirror Computing) and The Triad like the payment | builder | - | `src/core/objective_progress.py`, `src/core/objective_payment.py`, `tests/test_objective_progress.py` (+ `tests/factions/test_deepwrought.py`, `tests/rulings_general/test_rulings_r_abilities_coex.py`, `docs/rules/R62.md`) | done |
| T-0808 objectives: space stations are not planets (+ R23.1 line), catalog dock lookup, Push Boundaries test | builder | T-0807 (same `objective_progress.py`) | `docs/rules/R23.md`, `src/core/objective_progress.py`, `tests/test_objective_conditions.py` | done |
| T-0809 objective evaluations once per web-data build (measure first) | builder | - | `src/api/web_data.py`, `src/api/web_objectives.py`, `src/api/web_points.py`, `+tests/test_web_objectives_memo.py` (+ `src/api/web_game.py`, `src/core/objectives.py` evaluator param) | done |
| T-0811 Proxima Targeting VI stops writing the Harrow round-end bombardment marker (rulings 2026-12-20) | builder | T-0801 (same `battle.py`) | `src/core/battle.py`, `src/core/hooks/factions/bastion.py`, `tests/factions/test_bastion.py` | done |
| T-0812 combat assign-window openers + hit-target parser merged (user: before the night run) | builder | T-0811 (same `battle.py`); characterization tests first | `src/core/battle.py`, `tests/test_battle.py` (or `+tests/test_battle_assign_openers.py`) | done |
| T-0810 contract guard: every Activity action has its own feed headline (plan follow-up) | builder | T-0768 (`activity.py`), T-0769 (`describeActivity.tsx`) | `src/core/activity.py` (`ACTIVITY_ACTIONS` only), `+tests/test_activity_contract.py`, `describeActivity.tsx` + its tests only if cases are missing | done |
| T-0813 bot move refused under the game lock on a stale seq (409 `X-Expected-Seq`) | builder | - | `src/api/bot_runner.py`, `src/api/app.py`, `tests/engine/test_bot_runner.py` | done |
| T-0814 idle bot loop skips the legal scan on an unchanged, window-free seq | builder | T-0813 (same files) | `src/api/bot_runner.py`, `tests/engine/test_bot_runner.py` | done |
| T-0815 delete core helpers nothing calls | builder | - | the 16 `src/core/**` files listed in the ticket, `tests/test_pax_literal_guard.py` | done |
| T-0816 tests call the production path; test-only core helpers deleted | builder | T-0815 (shares `fracture.py`, `galvanize.py`, `planet_stats.py`, `relic_actions.py`) | the 11 helper modules + test files listed in the ticket table | done |
| T-0817 delete five unused frontend modules | builder | - | `frontend/src/domains/objectives/components/ObjectiveSeatMatrix/`, `frontend/src/shared/ui/Shimmer/`, `frontend/src/domains/cards/components/{ExplorationCardBack,RelicDeckCardBack,SecretDeckCardBack}/` (+ old deck detail windows and gradient utility classes, user decision 2026-12-20) | done |
| T-0818 drop unused `postcss` / `prettier` dev dependencies | builder | T-0748 committed (`frontend/package.json`) | `frontend/package.json`, `frontend/package-lock.json`, `frontend/postcss.config.cjs` | done |
| T-0819 vote screen counts Predictive Intelligence only on top of ordinary votes (T-0782 frontend follow-up) | builder | T-0782 | `frontend/src/domains/agenda/agendaView.ts`, `frontend/src/domains/agenda/VoteStep.tsx`, `frontend/src/domains/agenda/agendaView.test.ts`, `AgendaOverlaySpecial.test.tsx` | done (follow-up idea: Senate `voterSeats` ignores Executive Order trade goods) |
| T-0820 TableRoll layout test reads the turn-controls slot from its current CSS file | builder | - | `frontend/src/domains/dice/TableRoll.layout.test.ts` | done |

Block 98 notes (director, 2026-12-21) - online beta (`docs/plans/online-beta.md`, T-0248 split):
- User decisions 2026-12-21 (Polish grilling): beta date dropped (after the user's playtest); 0 zł on the user's
  PC behind Tailscale Funnel (domain later); own accounts with admin-only invite links, no Supabase; any account
  creates tables (public / private), several tables at once (D1 = A, measured 4-5 tickets, no router changes);
  2-min disconnect -> bot covers, back at once; history "bot (for <nick>)"; local exe / `start.cmd` play stays
  login-free; landing page static on Cloudflare Pages.
- Order: T-0829 -> T-0830 first (gate row D). Then lanes (disjoint files):
  T-0831 -> T-0832 -> T-0834 -> T-0835 -> T-0836 -> T-0837 -> T-0839 -> T-0838 (designer) | T-0833 (parallel with
  T-0831 / T-0832, before T-0834). T-0840 after T-0834 + T-0835 + T-0821 + T-0823 and the user's answer on the
  covered-seat count. T-0841 after T-0840 + T-0837. T-0842 after T-0837 (the user runs the wizard). T-0843 after
  T-0842. T-0844 last.
- Overlaps with open tickets: T-0821 / T-0823 own `src/core/activity.py` / the Activity renderer (T-0840 waits);
  T-0833 runs the full suite - never alongside T-0830's arena run.

Block 97 notes (director, 2026-12-20) - ponytail repo audit, findings 1-6:
- User decision 2026-12-20 (Polish): "przygotuj od 1 do 6". Source: the director's whole-repo ponytail audit
  (bot runner measured on `saves/game-20261219-203317.db`: ~343 ms of event loop per idle tick with 4 bots).
- Lanes (disjoint files): T-0813 -> T-0814 | T-0815 -> T-0816 | T-0817 | T-0818 (after T-0748). All targeted
  pytest / vitest only. T-0813 / T-0814 go before the T-0257 night run (the night run plays bots).
- Not ticketed: knip's ~440 unused frontend exports (finding 7, nice to have).

Block 96 notes (director, 2026-12-20) - everything ticketed runs BEFORE one single night run:
- User decision 2026-12-20 (Polish): "nie chcę robić 2 nocnych przebiegów" - every open ticket below runs before
  T-0257, nothing is parked for later. (An earlier same-day "park the UI" note is withdrawn.)
- UI lane, **no screenshots anywhere, one pass each, no iterating on 1-3 px**, the user reviews in the game:
  T-0775 (2 nits + commit, first) -> T-0783, T-0784 -> T-0785, T-0786, T-0760 (one designer at a time; T-0760's
  geometric e2e never with another e2e). **T-0748 runs LAST in the UI lane** (its baselines are shot once on the final
  look; the user OKs one contact sheet - the only screenshots left). Until then its uncommitted code stays in the tree:
  never stage it with another ticket.
- T-0749: row E = T-0741 + T-0748 summaries (original scope kept); code + tests any time, `gate --write` after T-0748.
- Combat lane: T-0800 -> T-0801 -> T-0811 (Proxima dead marker, rulings 2026-12-20) -> T-0812 (opener/parser merge,
  user: before the night so the night tests it; characterization tests first).
- New: T-0810 (Activity action contract guard, `docs/plans/hotspot-audit.md` follow-up), after T-0768 + T-0769.
- T-0787 rewritten (user 2026-12-20): NOT graphics out of git / no history rewrite; it deletes old test screenshots
  (images only) from the local `fuzz_reports/` (~23 GB). Any time no e2e / fuzz run is active; best right before the
  night run.
- T-0767 rewritten (user 2026-12-20): in-game lore of `ed1`/`ed2` already works; the Codex tile drops the lore of
  later copies - it now shows every copy's official text. No text to choose.
- T-0257 night run waits for ALL of the above committed.

Block 95 notes (director, 2026-12-19) - hot-spot audit of existing code (`docs/plans/hotspot-audit.md`):
- User decision 2026-12-19 (Polish): audit the most-changed modules with `ponytail-audit`, 4 per wave, fixes land
  BEFORE the T-0257 night run so the bots exercise the fixed code. Wave 0 -> T-0768..T-0774; agenda rules
  questions went through `rulings` + user decisions (2026-12-19: PI is only "additional votes", never the sole
  source; Veto on an empty deck follows the literal card order, the vetoed card may come back) -> T-0780..T-0782
  (T-0775 is taken by a parallel session's designer ticket). Wave 1 (`battle`, `production`, `reaction_pause`,
  `objective_progress`): 11 Must findings, all re-read by the director -> T-0800..T-0809 (ids from T-0800 to stay
  clear of the parallel session's T-078x designer tickets). The stop rule did not fire; wave 2 follows the night run.
- Lanes (disjoint files): T-0768 | T-0769 | T-0770 -> T-0771 -> T-0780 -> T-0781 -> T-0782 | T-0772 | T-0773 |
  T-0774 | T-0800 -> T-0801 | T-0802 | T-0803 -> T-0804 -> T-0805 | T-0806 | T-0807 -> T-0808 | T-0809.
  All are targeted pytest / vitest only; none runs with an e2e or night run. Priority inside the block: T-0800,
  T-0801, T-0806 (stall / lost-window area of gate row D) first; T-0774 is optional (no bug, guard tests only).
- Deferred to after the night run (not ticketed): the four near-copy hit-assignment window openers in `battle.py`
  (`:628-652, 1919-1949, 2943-2969, 3194-3223`) and the duplicated hit-target parser (`:382-396` vs `:494-507`) -
  a risky refactor in the stall area; the Proxima Targeting VI `bombardment` flag question (`battle.py:330-331`
  vs `objective_events.py:621-626`, needs a rules check).

Block 94 notes (director, 2026-12-19) - follow-ups, freeze lifted:
- User decisions 2026-12-19 (Polish): freeze rule lifted; every open follow-up of the 2026-12-19 block is
  ticketed (T-0752..T-0760); T-0726 closes without the second (`explore=0.3`) run.
- Order: first close T-0726, T-0750, T-0741 (uncommitted, see `docs/handoff/ACTIVE.md`); T-0752 scribe any time.
  T-0759 before the T-0737 real full run. T-0756 -> T-0754. T-0750 -> T-0755. T-0741 -> T-0760 (e2e lane, one at
  a time with T-0748). T-0753, T-0757, T-0758 any time (disjoint).
- T-0731 NIT "phase_next known gap" is already closed (`tests/engine/fuzz.py:155-157`,
  `tests/engine/test_fuzz_probes.py:101-105`); no ticket.
- T-0740 NIT "720 px minimum unreachable at 1280x720 + Activity" is accepted as the T-0741 edge-clamp exception;
  no ticket unless the user wants the layout changed.

Block 90 notes (director, 2026-12-19; live steps 10-11):
- T-0721 window sweep run 3 never runs with T-0257 or another pytest/e2e run; no write to `frontend/src/**`
  while `npm run e2e:windows` runs.
- T-0257 night audit runs after T-0721.
- Greedy as app tester (user decision 2026-12-19, overrides the freeze for T-0727/T-0728): "the bot should test
  the app - hangs, errors - and play everything; it does not need to be balanced". Order T-0727 -> T-0728 ->
  T-0726 Step 2. When T-0257 runs its greedy games after these are committed, it uses an
  `explorer=greedy:explore=0.3` contestant (the orchestrator records the exact command in T-0257's Result).

Block 91 notes (director, 2026-12-19) - full bot test:
- User decision 2026-12-19 (Polish): "mi zaleĹĽy gĹ‚Ăłwnie na porzÄ…dnym sprawdzeniu ale nie chcÄ™ robiÄ‡ bezsensownych
  przejĹ›Ä‡, bo one trwajÄ… bardzo dĹ‚ugo, dĹ‚uĹĽej niĹĽ mĂłwisz ... chcÄ™ ĹĽeby ten peĹ‚ny test botĂłw miaĹ‚ wszystkie
  mechanizmy". Overrides the freeze for T-0729..T-0737. The user also counts this as approval of the Schemathesis
  dev dependency (T-0735); if they withdraw it, T-0735 goes `blocked`.
- Lanes (disjoint files): fuzz lane T-0729 -> T-0730 -> T-0731; greedy lane T-0727 rework -> T-0728 -> T-0732;
  both join at T-0733. T-0734 and T-0735 any time. T-0736 alone on the CPU (e2e). T-0737 last.
- Smoke runs inside these tickets are short by design (1-2 rounds). No long run until T-0737 is done.
- T-0257 (night audit) is re-planned to run `scripts/full_bot_test.py` after T-0737 instead of its
  phases 1-4; the orchestrator records the command and per-phase caps in T-0257's Result.
- Not ticketed on purpose: Hypothesis state machine and a delta-debugging minimizer (fuzz bundles already give
  one-step reproducers); revisit if multi-step findings (state drift) appear.

Block 92 notes (director, 2026-12-19) - window slots:
- User decision 2026-12-19 (Polish): fixed default window places, the player drags them afterwards, one "reset window
  positions" button; stop re-checking the layout by screenshots. Overrides the freeze for T-0738..T-0741. The slot
  remembers the drag (all decision windows share the `decision` slot).
- Two decision windows at once: unchanged - the existing floating stack shows only the newest, older ones wait as
  pills (`AppModal.tsx:73-120`). The user did not ask to change it.
- Order: T-0738 -> T-0739 -> T-0740 (designer, user reviews) -> T-0741. Frontend lane only; disjoint from the bot
  lanes (T-0729..T-0737), but T-0741's e2e never runs with T-0736 or T-0257.
- User decision 2026-12-19 (orchestrator session): T-0741's geometric test replaces the screenshot sweep in gate
  row E. Director: write the gate follow-up (`src/audit/gate.py` row E, `gate_manual.json`, GATE.md) after T-0741.

Block 93 notes (director, 2026-12-19) - release scope and self-testing:
- User decisions 2026-12-19 (Polish): (1) v1 ships official content only, PAX 1.1 is v1.1 and an optional DLC
  switch, plus "nobody sees the PAX bar in the menu, show that it can be enabled, and it must not uncheck itself";
  (2) ticket the director's testing ideas 1-4 (live invariants, auto reports, report -> test, visual approval);
  ideas 5 and the conveniences wait in the Backlog until after the first full game; (3) the geometric test and the
  approved baselines replace the screenshot sweep in gate row E. Overrides the freeze for T-0742..T-0749.
- Priority: T-0742 and T-0745 first (they turn every game into a test before the user's playtest, step 12);
  T-0743 -> T-0744; T-0746 after T-0738; T-0747 after T-0745; T-0748 then T-0749 last.
- T-0257 night audit scope: official content first (PAX runs are informational for v1).
- File overlaps: T-0742 and T-0749 both edit `gate.py` (T-0749 after T-0742); T-0742/T-0749 edit `QUEUE.md` and
  `AGENTS.md` - one at a time, and not while another session edits `QUEUE.md`.

## Parked (user decision 2026-12-11)

Not part of the "tested, cards match their text, playable" goal. Do NOT pick these up until the user un-parks them;
their ticket status stays as it is (`open` / `review`) so no history is lost.

| Ticket | Why parked |
|---|---|
| T-0148, T-0149, T-0150, T-0151, T-0152 animations | polish, after the release gate is green |
| T-0250, T-0264, T-0278 trailer | trailer stopped by the user 2026-12-10 |
| T-0248 online beta (Cloudflare Tunnel, Supabase) | after the release gate is green |

Not parked: T-0087 (player-facing error messages) - runs before the user's manual playtest (gate row F).

re the user's manual playtest (gate row F).

