# Night audit plan - official TI4 + PAX (written 2026-12-08)

Open a **new** `orchestrator` session and give it this file: "Read `docs/handoff/NIGHT_AUDIT.md` and execute it."
The session only coordinates: every ticket goes to a DeepSeek or free Savant worker (`builder`, `scribe`,
`reviewer`; see "Models"). No `designer`, no Claude workers, no fixes, no commits.

## Goal of the user

A 100 % check of the app without the user playing hundreds of games: every component does what its text says and
reaches the player, every decision window appears, is readable and can be acted on, every action card can really be
played by a human before its window closes, and a whole game is playable to the end on both content sets.

What "100 %" means tonight - each line is covered by one ticket:

| Area | How it is covered | Ticket |
|---|---|---|
| Robustness (crashes, stalls, lost cards/tokens, illegal moves accepted) | random fuzz, every faction, every action card and relic dealt into some hand | T-0252 official, T-0253 PAX |
| Every component (cards, leaders, techs, notes, relics, agendas, abilities) | static sweep over the catalog: effect, channel to the player, flow scenario, rulings gaps | T-0254 |
| Action cards a human can actually play | each card classified (waits / holder-gated / rewind / slips / unreachable) and proven on a real game with a fast opponent | T-0255 |
| Every decision window | saved games from fuzz (T-0252, T-0253) and from every flow scenario (T-0258), opened in the real UI at 1920x1080 and 1366x768, checked automatically and photographed | T-0256 |
| A whole game is playable | greedy vs greedy to 10 VP, 3/4/6 players, all factions | T-0257 |
| One answer | matrix verified / broken / not reached + top 15 findings | T-0259 |

## Models (user decision 2026-12-08)

Two pools, used together. Pass the free model with the subagent's `model` parameter:
`opencode/subq-savant-1.4-free#high` (verified in the model list: free, beta; variants `low`/`high`/`max`).

| Work | Model |
|---|---|
| Tooling that the reports trust: T-0252, T-0254, T-0255, T-0256, T-0258 | `builder` on its default DeepSeek |
| Runs only (sizing, running, replaying failures, writing the report): T-0253, T-0257 | `builder` on `subq-savant#high` |
| Summary T-0259 | `scribe` on `subq-savant#high` |
| Reviews of T-0252/T-0254/T-0255/T-0258 | `reviewer` on DeepSeek **and** a second `reviewer` on `subq-savant#high`; a finding counts when either has `file:line` evidence |
| Overflow | when 4 DeepSeek agents run or DeepSeek hits its rate limit, the next ticket goes to `subq-savant#high` instead of waiting |

A Savant ticket gets the same brief and the same QA check by this session as a DeepSeek one. If Savant returns a
thin or wrong result twice, give the ticket to DeepSeek and note it in `## Night result`.

## Order (dependencies, not clock times)

At most 4 DeepSeek agents plus up to 2 Savant agents at once. Start a ticket as soon as its dependencies are
`review` or `done`.

1. **Wave 1, in parallel:** T-0252, T-0254, T-0255 (no shared files).
2. **After T-0252:** T-0253 and T-0258 in parallel (T-0253 only runs the fuzzer; T-0258 owns `flow_harness.py`).
3. **After T-0253:** T-0257 (heavy CPU; never at the same time as a fuzz run).
4. **After T-0252, T-0253 and T-0258** (T-0257 may still run): T-0256.
5. **Last:** T-0259 (`scribe`), when every other ticket is `review`, `done` or `blocked`.

File ownership (no two running tickets share a file): T-0252 `tests/engine/fuzz.py`, `test_fuzz_games.py`;
T-0254 `+src/audit/compliance_sweep.py`; T-0255 `+src/audit/action_card_windows.py`; T-0258
`tests/factions/flow_harness.py`; T-0256 `scripts/e2e_server.py`, `+frontend/e2e/audit/**`, `frontend/package.json`;
reports in `docs/audit/2026-12-09/`, artefacts in `fuzz_reports/` (git-ignored).

## Per ticket

1. `builder` gets the ticket path and the standard brief (files in scope, QA commands, "ambiguous or unsourced
   rule: `blocked`, write the question, stop").
2. When it returns: read `## Result`, run the ticket's `## QA` yourself, check `git diff --stat` - only the files
   the ticket owns may change; any edit in `src/core/`, `src/api/`, `src/engine/` or `frontend/src/` is rejected.
3. QA red: send the exact output back to the same builder once. Red again: `blocked` with the question, go on.
4. Green: `status: review`. Never `done`, never commit - the morning review does that.
5. `reviewer` on the new code of T-0252, T-0254, T-0255, T-0258 (tooling that the reports trust).

A finding (crash, stall, broken card, unreadable window) is a result, never a reason to edit game code tonight.

## Hard rules

- Trailer files of the paused second chat are untouched by everyone: `frontend/trailer/**`, `docs/trailer/**`,
  T-0250, T-0251, and the modified `frontend/src/domains/effects/BoardEffectsZone*`,
  `frontend/src/domains/map/components/PlayerStatsArea.tsx`, `frontend/src/styles/cleanView.css`.
- `saves/` of the user stays untouched (e2e uses its own temp dir; fuzz and arena write to `fuzz_reports/`).
- Never `git add`, never commit, never push.
- When everything is finished: `briefer` writes the morning handoff into this file's `## Night result` section
  (status of each ticket, path of `SUMMARY.md`, path of the gallery `fuzz_reports/windows/shots/index.html`).

## Not covered by this audit (say so in SUMMARY.md)

- Whether each effect does *exactly* what the text says in every edge case: that is the rulings tests and the
  base + PoK + Thunder's Edge rulings audit the user runs in another chat. Tonight checks that an effect exists,
  reaches the player and does not break the game.
- Taste: automatic checks catch off-screen, covered, clipped or tiny text; "ugly" or "confusing" needs a human
  look at the gallery.
- Two real humans on two machines over the network: only the existing `network-game` e2e spec.
- Screens that are not decision windows (menu, lobby, setup, library, overlays): only the existing e2e specs.

## Morning (fresh session, not this one)

`git status`; each ticket's `## Result`; `SUMMARY.md`; the gallery; then the orchestrator turns the findings into
fix tickets. The action-card design decision (a "Wait!" button for everyone vs more protective pauses) is taken with
the user from `ACTION_CARD_WINDOWS.md`.

## Night result

Superseded for the next session by `docs/handoff/ACTIVE.md` §0 (T-0256 is now `review`; cleanup tickets
T-0260..T-0263 added; commit plan and fix order there). The table below is the state at night close.

Nothing is committed. Morning order: `git status`, each ticket's `## Result`, `SUMMARY.md`, the gallery, then fix tickets.

| Ticket | Status | Note |
|---|---|---|
| T-0252 | review | attempt 2 after two reviews; Iconoclast "5th mech" = harness artefact |
| T-0253 | review | PAX run 98 min; first launch cut by a tool timeout, rerun hit the same 6 failures |
| T-0254 | review | attempt 2 after two reviews |
| T-0255 | review | attempt 2 after two reviews |
| T-0256 | in-progress | final `npm run e2e:windows` still running at close; `WINDOWS.md` and the gallery exist - check its `## Result` first |
| T-0257 | blocked | cut by user decision after 6 official 6-player games, ~48 min each |
| T-0258 | review | attempt 2 after two reviews |
| T-0259 | review | |

The answer: `docs/audit/2026-12-09/SUMMARY.md` (matrix + top 15 findings).
Gallery `fuzz_reports/windows/shots/index.html`; window indexes `fuzz_reports/windows/{official,pax,flows}/index.json`.

Commits: T-0258 (`tests/window_dump.py`) imports from T-0252's `tests/engine/fuzz.py` - commit together or after T-0252.
`tests/engine/fuzz_seeds.json` was changed by `--record` in both T-0252 and T-0253. `docs/audit/` is untracked, so stage
files by name. Trailer files of the paused chat stay untouched.

Still open: the action-card design decision ("Wait!" button vs more protective pauses) with the user, from
`ACTION_CARD_WINDOWS.md`; and whether T-0257 is re-run or re-scoped.
