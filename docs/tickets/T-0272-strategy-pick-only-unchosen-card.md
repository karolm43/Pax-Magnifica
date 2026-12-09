---
id: T-0272
title: Strategy pick - a forbidden card is allowed only when it is the only unchosen card (bot and core)
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

A player who may not choose a strategy card (PAX agenda forbidding Politics) still picks it when it is the only
unchosen card left, so the strategy phase never stalls. The bot stalled because it never offers that pick (PAX
seed 4/agenda, round 4). Core also allows the forbidden card in a case the card text forbids.

## Context

- Rulings (checked by `rulings` 2026-12-09): `R_strategy_phase.md:15`; `docs/rules/R13.md:22,31-38`; card text
  `assets/data/agendas/absol.json:461` ("cannot choose Politics unless it is the only unchosen strategy card").
- Finding: `docs/audit/2026-12-09/FUZZ_PAX.md` Findings 3; replay command there.
- Core: `src/core/strategy_phase.py:290-300` allows a forbidden card when no other non-forbidden free card
  exists. The card says "the only unchosen strategy card": with two free cards, both forbidden for this player,
  the text forbids both, so check what the rules say then. If the card text leaves that case without a legal
  pick, stop and set `blocked` with the exact question - do not invent a rule.
- Bot: `src/engine/legal.py:491-492` filters by `forbidden_picks` with no exception -> empty candidates.

## Steps

1. `src/core/strategy_phase.py` - the exception follows the card text ("only unchosen"); expose one predicate
   (e.g. `can_pick(state, player, card)` / `legal_picks(...)`) if none exists.
2. `src/engine/legal.py` - build pick candidates from that core predicate, no duplicate rule.
3. Tests: core - one free card, forbidden -> allowed; two free cards, one forbidden -> forbidden refused;
   engine - one free forbidden card -> the bot has exactly that candidate. Cite the card in the docstring and
   any ruling ID from `uv run python -m tests.rulings R_strategy_phase`.
4. Re-run the seed 4 replay.

## Done when

- The seed 4 replay finishes the strategy phase.
- Core and bot share one predicate; tests pass.

## QA

```bash
uv run pytest -q tests/test_strategy_phase.py tests/engine/test_legal_choices.py tests/test_ruling_coverage.py
uv run python -m tests.engine.fuzz --corpus
uv run ruff check src/core/strategy_phase.py src/engine/legal.py tests
uv run mypy src/core/strategy_phase.py src/engine/legal.py
```

If a named test file does not exist, use the one that covers the module and say so in `## Result`.

## Out of scope

- `src/engine/legal_tactical.py` (T-0266 in progress). Other PAX findings (T-0271, T-0273).
- Trailer files of the parallel session.

## Result

Changed files:

- `src/core/strategy_phase.py` - `legal_picks` (the one pick predicate), `can_pick`, `unchosen_initiatives` and the
  private `_barred_initiatives`; `forbidden_picks` stays as the raw union (readers, tests) and `pick_strategy_card`
  now validates through `can_pick`.
- `src/engine/legal.py` - `_strategy_phase` builds its candidates from `legal_picks`; no pick rule in the bot.
- `tests/test_strategy_phase.py` - three core cases (only-unchosen allowed, two free refused, disgrace "if able").
- `tests/engine/test_legal_choices.py` - the bot offers the only unchosen card of a barred player; the recipient
  test now patches `legal_picks` instead of the three pieces the bot no longer reads. This file also carries two
  uncommitted `test_granted_sustain_*` tests from another session (not mine, untouched).

Design note (the case the ticket asked about). Two unchosen cards, both barred: the texts do NOT leave the player
without a legal pick. Public Disgrace is conditional ("must choose a different strategy card instead, if able"), so
its ban lapses when the only other free card is barred by the law; the PAX law is absolute ("only unchosen"). A
single uniform "only unchosen" rule over the union would create a NEW reachable stall (4 players, last pick
disgraced with exactly Politics + the disgraced card left), so `legal_picks` applies each source's own text. The
third core test pins that case. No `## Question` needed.

QA (all run in this session unless marked):

- `uv run pytest -q tests/test_strategy_phase.py tests/engine/test_legal_choices.py tests/test_ruling_coverage.py`
  -> **102 passed** (twice, on the final tree: 409 s and 568 s).
- `uv run ruff check src/core/strategy_phase.py src/engine/legal.py tests` -> **All checks passed!**
- `uv run mypy src/core/strategy_phase.py src/engine/legal.py` -> **Success: no issues found in 2 source files**.
- Corpus: **not run by builder, orchestrator runs it per batch** (user decision: three parallel corpus runs
  starved each other; the orchestrator killed the single-process `--corpus`).
- Seed 4 replay (FUZZ_PAX Findings 3), before the docstring-only edits, production lines unchanged since:
  `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_agenda_seed4.json --out fuzz_reports/replay_pax`
  -> `OK  seed=4      agenda  players=4 round=9 steps=1902  1006.4s`, `1 games, 1902 steps, 0 failed`, 65
  `strategy_pick` moves. The round-4/731-step stall is gone; the only rejected default candidate left is
  `action_card_play hack` (17 rejections, finding 5, other tickets).
- Extra regression sweep of callers: `uv run pytest -q tests/test_hold_rewind.py tests/test_triggers.py
  tests/test_pax_agendas_3.py tests/rulings_general/test_rulings_agendas.py` -> 165 passed.
- `tests/test_tickets.py` is red only on another session's `T-0265-trailer-script-v3.md` (frontmatter not on line
  1); this ticket passes that guard.

Skipped: full `pytest`/`mypy src tests` (out of scope), frontend (no UI change needed - the picker already offers
every unpicked card and the server decides), and `--corpus` (orchestrator, above).

Open questions / notes:

- `src/core/skip_flow.py` (God-Mode autofill, not touched) picks `min(free)`; in the exotic two-free-both-barred
  case the new predicate can now refuse that card where the old union rule accepted it. Reachable only through
  God-Mode skip with the PAX law and Public Disgrace on the last picker.
- If a future law barred several cards so that every free card is barred, `legal_picks` returns an empty list - a
  state with no rule (documented in the docstring, not guessed).

### Anti-vacuity

1. Bot. Temporarily restored the pre-T-0272 candidate line in `_strategy_phase`
   (`picked_initiatives | forbidden_picks`), then
   `uv run pytest -q tests/engine/test_legal_choices.py::test_strategy_phase_offers_the_only_unchosen_card_of_a_barred_player`
   -> FAILED at `tests/engine/test_legal_choices.py:1417`: `assert [] == [(3, None)]` (no candidate at all - the
   seed-4 stall). Restored the `legal_picks` line -> 1 passed.
2. Core. Temporarily replaced the `legal_picks` body with the pre-T-0272 rule (`free - forbidden`, else all free),
   then `uv run pytest -q tests/test_strategy_phase.py -k "forbidden_card or disgraced_card"` -> FAILED
   `test_disgraced_card_stays_pickable_when_the_other_unchosen_card_is_barred` at
   `tests/test_strategy_phase.py:584`: `assert [3, 8] == [8]` (the old union rule let the barred Politics through
   while two cards were unchosen). Restored -> 3 passed (36 in the file).
3. The two core cases named in `## Steps` already passed under the old rule - they pin the new public predicate,
   not the behaviour change; tests 1 and 2 above are the ones that fail without it.
