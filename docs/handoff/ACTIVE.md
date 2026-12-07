# Night session 2026-12-08 - PAX phases 3+4, then 5 (written 2026-12-07 late evening)

You are the Opus orchestrator in a fresh session. The user is asleep; the Claude limit is fresh (100 %), so you may
run `designer` freely (one at a time) for phase 5. Talk to the user in Polish in the morning report. Never push.

## Goal (user, 2026-12-07)

A working, verified app. Tonight: every engine gap found by the PAX rulings corpus is fixed (phases 3+4); if time is
left, phase 5 (PAX windows in the frontend). The morning brings phase 6 (full verification + the user's manual PAX
game).

## State at handoff

- Committed today (latest first): `66e2c416` rulings corpus (9 files, ~1150 points, 8 user answers as [U]),
  `e1ce34c0` ABS/BSP badges removed + even library headers, `94b0d496` relic-unit lore, `25dcef09` T-0083,
  `786c0a71` T-0082, `7bfa74b5` T-0190, `8f11ce2c` T-0194, `757ec5f6` T-0193, `5d457be1` T-0136, `6862ec8f` T-0188,
  `ec1510b2` T-0187, `2002f9fd` T-0186, `be7376fb` T-0192 (ticket guard), `06bca045` PAX batch.
- In flight at handoff (check `git status` and each ticket's `## Result` first; a running builder may still finish):
  - T-0191 PAX Covert Legislation - builder (files `assets/config/pax.json`, `src/core/agenda_phase.py`,
    `hooks/agendas_pax_4.py`, `active_effects.py`, several tests). Verify (reviewer + targeted QA + full non-engine
    suite), then commit.
  - T-0195 Rules browser: PAX topics in the normal groups, one gold-seal PAX mark - builder.
  - Components library QoL (no ticket): keep the open card across the PAX toggle; PAX marks on PAX-changed techs and
    units - builder. Review the screenshots, commit with a PROGRESS line.
  - Untracked probe scripts `tools/_probe_t0191*.py` (if present) are T-0191 debris - delete after it lands.

## Plan for tonight

1. Finish the three in-flight items above.
2. Lanes in `docs/tickets/QUEUE.md` "Night 2026-12-08": A agendas (T-0189 -> T-0197 -> T-0198 -> T-0196),
   B Firmament + relics (T-0200 -> T-0201 -> T-0199), C cards + leaders (T-0203 -> T-0204 -> T-0202),
   D tech + misc (T-0205 -> T-0206 -> T-0207 -> T-0208 -> T-0209). Run lanes in parallel, one ticket per lane.
   Every ticket: builder -> independent `reviewer` -> fix round -> your targeted QA -> PROGRESS entry -> commit
   (explicit paths). Every ticket cites the `docs/rules_pax/*.md` points it implements; update the file's
   `## Implementation gaps` entry when fixed; `uv run python -m src.audit.pax_coverage --write` when a card leaves
   `partial`/`text-only`.
3. One `scribe` pass of `docs/rules_pax/C_relics.md` with the humanizer skill (wording only, classes and src kept).
4. Phase 5 if time is left - PAX windows in the frontend. Split each into a logic ticket (`builder`: data, state,
   tests, a plain working UI) and then a `designer` ticket (look and motion only, Opus, one at a time):
   Hyperlane Development Program foreign-ship passage consent offer; Trade Convoys in the production window;
   Military Support in the strategy window; Imperial window `mecatolVPBlocked`; Support for the Throne tokens
   (`promissoryTokens` in web-data); Emergency Session row in `AgendaHistory.tsx` (`{"emergency": true}` renders
   blank); a board marker for a placed relic (`placedRelics`, Luxarch); Crown of Thalnos roll sprite; any window the
   night tickets list in their Results (Integrated Economy placement, Graviton sustain, PWS2 hit choice).
5. Before stopping: full suite once (`uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`, plus
   `tests/engine/test_legal_windows.py` and `tests/engine/test_fuzz_games.py` if engine files changed), ruff + mypy
   `src tests`, frontend tsc/eslint/vitest on touched folders; `uv run python -m tests.engine.fuzz --corpus --jobs 6`;
   then overwrite this file with the morning brief (done, blocked, decisions for the user).

## Rules for tonight

- **Anti-vacuity check, mandatory (user decision 2026-12-07):** every ticket's `## Result` has `### Anti-vacuity`:
  the builder reverted the production change, showed the new test failing, restored it green
  (`.opencode/agents/builder.md`). No such section ⇒ the ticket goes back to the builder before review.

- DeepSeek rate limit: max 4 DeepSeek agents at once; overflow (reviews, rulings checks) on
  `opencode/subq-savant-1.4-free#high` via the `model` parameter. If a DeepSeek agent hits "Rate limit exceeded" it
  retries by itself - do not start more.
- Rulings are the authority: `docs/rules_pax/*.md` (our corpus, in force), `docs/rules_tirules/` (official),
  `docs/rules_pax/SOURCE_absol_faq.md` (official for Absol). An unsourced rule question -> ticket `blocked` with the
  question; collect them for the morning; never guess.
- DeepSeek builders cut corners (dead clauses, tests calling private helpers, "coded" claims): every ticket gets an
  independent reviewer; tests must drive the real path (API flow for player-usable components).
- Commit discipline: explicit paths, never `git add .`, English messages, a PROGRESS entry per ticket; never push.
- Designer: animations need a vitest test; tone rule `docs/ANIMATIONS.md`; stills to `frontend/test-results/<ticket>/`;
  servers on free ports only (never :5173/:8000). The user accepts visuals in the morning - commit them, list them.

## Decisions (user, 2026-12-07)

- PAX must be finished and audited; base-game audit later. The whole rulings corpus first, then the fixes (done).
- Rulings answers ([U]): Seethe captures every unit except the Obsidian's own; returned ground forces to a planet or
  the space area; Plots Within Plots needs a plot card in hand; Elder Qanoj ground forces only; Mathis' primary is not
  a strategic action; Arms Reduction Against places ships even without research; Moyin's Ashes discount 1 in total;
  Tactical Bombardment hits are assigned by the card's player.
- Absol FAQ outranks orchestrator decisions (Affirmation draws a secret objective; Research Grant is a normal research).
- No "ABS"/"BSP" badges; the PAX mark is the only marker. Rules browser: PAX rulings in the tirules style.
- Humanizer gate for player-facing text: rulings, lore, error messages (T-0087).
- Animations: units and heroes only; T-0148..T-0152 stay frozen.

## Still open, not tonight unless asked

T-0087 (player-facing error messages - touches core files everywhere, run when no lane holds core), phase 6 gate,
base-game audit. Follow-ups: `cardLore.ts` 50 stale Absol agenda aliases (T-0082 note); T-0172 findings 3/6/7;
ANIMATIONS_LORE header counts.
