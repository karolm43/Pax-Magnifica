---
id: T-0184
title: Bot game fuzzer plays PAX 1.0 games
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Random bot games through the real API can run on the PAX 1.0 content set, so PAX cards (decks, relics,
agendas, mechs, promissory notes, Tyrant's Lament / Plenary Orbital) are exercised by the same invariant checks
the official game gets. Today the fuzzer always builds `StaticDataRegistry()` (official only), so no PAX card has
ever gone through it.

## Context

- User request 2026-12-07: PAX was built over many sessions (incl. night runs) and verified only by targeted
  tests; run the fuzzer on PAX.
- `tests/engine/fuzz.py` — `run_game(registry, seed, ...)`, worker registry `:1188-1202`, `_jobs` `:1205`,
  `main` `:1263` (argparse), every `StaticDataRegistry()` call (`:1196`, `:1232`, `:1258`, `:1321`).
- `tests/engine/driver.py:118-170` `BotTable` — creates the game via `create_app(registry=...)` and `/game/new`
  with a `players` list; PAX games are created with `"pax": True` (see `tests/engine/test_bot_runner.py:479-540`).
- `src/arena/match.py:69` `arena_registry(content_set)` builds the PAX registry for bot matches — reuse it, do
  not write a second builder. `src/core/variants.py:55-56` `OFFICIAL`, `PAX`.
- `tests/engine/test_fuzz_games.py` — small pytest set; `tests/engine/fuzz_seeds.json` corpus.
- No rules change — test infrastructure only. No rulings step.

## Steps

1. `tests/engine/fuzz.py` — `--content {official,pax}` (default `official`); the registry is
   `arena_registry(content_set)` in every place that builds one (worker init, `_jobs`, sequential run, faction
   check); `run_game(..., content_set=...)` passes it on; the failure JSON records `content_set`; `--replay`
   and `--corpus` respect it (corpus entries may carry `"content": "pax"`).
2. `tests/engine/driver.py` — `BotTable(..., pax: bool = False)` sends `"pax": True` (and the shard copies
   default) to `/game/new`; assert the created game's `decks.content_set` matches the registry.
3. `tests/engine/test_fuzz_games.py` — 2 PAX seeds, 2 rounds, `mixed` scenario, must survive; one test that a
   PAX fuzz game really runs on `pax-1.0` (state `decks.content_set`, a PAX deck card id present).
4. Run a sample and report it — do NOT fix engine/core bugs it finds, list them:
   `uv run python -m tests.engine.fuzz --content pax --games 60 --rounds 4 --jobs 8 --out fuzz_reports/pax`
   and `--scenario combat` / `--scenario agenda` / `--scenario cards` with `--games 30` each. Put the summary
   (games, failures, distinct tracebacks with seed + scenario + first `file:line`) into `## Result`.

## Done when

- `--content pax` runs PAX games end to end; official runs unchanged (same seeds give the same games).
- New pytest cases pass; the sample run summary is in the ticket.

## QA

```bash
uv run pytest -q tests/engine/test_fuzz_games.py tests/engine/test_bot_runner.py
uv run ruff check tests/engine/fuzz.py tests/engine/driver.py tests/engine/test_fuzz_games.py
uv run mypy tests/engine/fuzz.py tests/engine/driver.py tests/engine/test_fuzz_games.py
```

## Out of scope

- Any fix in `src/**` — failures go to `## Result` for new tickets.
- Files with uncommitted PAX work (T-0116, T-0119, T-0126, T-0130, T-0176) and T-0181/T-0182 files.
- `fuzz_reports/` is output, not committed.

## Result

PAX sample runs are wired and green infrastructure-wise; the 150 PAX games found **4 distinct
`src/**` problems** (listed below, NOT fixed — out of scope). Official is unchanged: the same
seeds still pass (pytest + a `--corpus` run), and `--content official` is the default.

### Changed files

- `tests/engine/fuzz.py`
  - `--content {official,pax}` (default `official`); `CONTENT_LABELS`/`content_set_of`/
    `content_label` map the CLI label to `variants.OFFICIAL` / `variants.PAX`.
  - Every registry construction goes through `arena_registry(content_set)` (worker init,
    `_jobs` `--faction all`, sequential run, `--faction` validation). `_worker_init` gets the
    content set as an initializer argument; `_registry_for` reuses it only for a matching job.
  - `run_game(..., content_set=...)` sets `GameResult.content_set`, passes
    `BotTable(..., pax=content_set == variants.PAX)`, and the failure JSON records
    `"content_set"`.
  - `--replay`, `--replay-file` and `--corpus` respect the content set: a bundle's
    `content_set` wins, a corpus entry may carry `"content": "pax"` (otherwise the CLI wins);
    corpus dedupe is now seed + scenario + content, and `record_failures` writes
    `"content": "pax"` for PAX failures.
- `tests/engine/driver.py` — `BotTable(..., pax: bool = False)` adds `"pax": True` to
  `/game/new` (the Shard of the Throne copies stay at the `pax.json` default, no field sent)
  and asserts `state.decks.content_set == registry.content_set` right after creation.
- `tests/engine/test_fuzz_games.py` — 2 PAX mixed seeds (2 rounds) must survive and keep the
  default candidate legal; one test opens a PAX `BotTable` and checks `decks.content_set ==
  pax-1.0`, `pax_shard_copies` set and a PAX-replaced relic id in the relic deck; one test that
  `record_failures` writes `"content": "pax"`.
- `tests/engine/fuzz_seeds.json` — intentionally **not** touched: the runs below found unfixed
  `src/**` bugs, and recording them would make `--corpus` red.

### QA (all run in this session)

| command | result |
| --- | --- |
| `uv run pytest -q tests/engine/test_fuzz_games.py tests/engine/test_bot_runner.py` | **30 passed** (370.5 s) |
| `uv run ruff check tests/engine/fuzz.py tests/engine/driver.py tests/engine/test_fuzz_games.py` | **clean** |
| `uv run mypy tests/engine/fuzz.py tests/engine/driver.py tests/engine/test_fuzz_games.py` | **clean** |
| `uv run python -m tests.engine.fuzz --corpus --jobs 1` (extra regression, official) | **6/6 OK**, 0 failed |

Skipped: the `--illegal` probe (the ticket's sample commands do not enable it; the runs used the
default 0.0). No ticket QA command was skipped. `--jobs` capped at 6 (another full pytest run was
active), not the ticket's 8.

### Sample runs (`--content pax --rounds 4`, `--jobs 6`)

| run | games | steps | failed |
| --- | --- | --- | --- |
| `--scenario mixed --games 60 --out fuzz_reports/pax` | 60 | 30 972 | 7 |
| `--scenario combat --games 30 --out fuzz_reports/pax/combat` | 30 | 16 830 | 1 |
| `--scenario agenda --games 30 --out fuzz_reports/pax/agenda` | 30 | 17 254 | 4 |
| `--scenario cards --games 30 --out fuzz_reports/pax/cards` | 30 | 16 364 | 1 |

Failure docs: `fuzz_reports/pax/fuzz_mixed_seed{9,11,16,33,35,39,42}.json`,
`fuzz_reports/pax/combat/fuzz_combat_seed14.json`,
`fuzz_reports/pax/agenda/fuzz_agenda_seed{14,18,22,27}.json`,
`fuzz_reports/pax/cards/fuzz_cards_seed11.json`.

### Found problems (for new tickets; no `src/**` change here)

1. **PAX law Economic Equality leaves commodities above the pinned value.**
   `AssertionError: p1.commodities 4 > value 3` — mixed seeds **11, 39**.
   First traceback frame: `tests/engine/fuzz.py:924` (`_Probe.__call__`, `check_invariants`).
   Cause: `absol_equality` "For" pins every commodity value to 3 via
   `economy.COMMODITY_VALUE_SET` (`src/core/economy.py:219-221`), but
   `src/core/hooks/agendas_pax.py:306 equality_for` only returns TGs / replenishes the top
   voter; it never calls `economy.cap_commodities` (`src/core/economy.py:226`), so a player
   with sheet value 4 keeps 4 commodities.

2. **Combat deadlocks in the AFB step when one side already stored its extra-dice pick.**
   `stalled: ... resolving Anti-Fighter Barrage` — mixed seeds **9, 16, 42**. No traceback
   (stall recorded at `tests/engine/driver.py:331`); state has
   `active_combat.step=AFB`, round 1, and `afb_picks[other side]` already set.
   `src/engine/legal_tactical.py:1088 _seat_with_afb_choice` returns True for a seat that
   still has an AFB extra-die source but has ALREADY picked, so it withholds the other side's
   `BattleAfb` and nobody has a legal action. Reachable in PAX because Plasma Scoring ("ps")
   registers `combat.afb_extra_dice` (`src/core/hooks/technologies_pax.py:1606`).

3. **PAX `covert` (Covert Legislation erratum) falls through as a manual agenda with no
   outcomes and stalls the agenda tie-break.**
   `stalled: ... step=TIEBREAK ... agenda_id='covert' ... outcomes=[] tied=[]` — mixed seeds
   **33, 35**; agenda seeds **14, 18, 22, 27**; cards seed **11**. No traceback (stall).
   `pax.json` maps `absol_covert -> covert` but does not list it in `inherit_official`, so
   `variants.official_active` is False under PAX and
   `src/core/agenda_phase.py:125-127 covert_legislation_active` turns the Covert mechanic off:
   `_open_card` runs with `hidden=None`, the erratum's target classifies as `manual` with no
   outcomes (`unresolvable=False`), everyone abstains, `src/core/agenda_phase.py:803-805
   _close_count` enters `TIEBREAK` with `tied=[]`, and `src/engine/legal.py:711-713` offers no
   `AgendaDecide`. Fix likely: treat the PAX errata as inheriting the official core rule (or
   make a `manual` agenda with no outcomes resolve without a vote).

4. **PAX Checks and Balances "Against" drops the VP provenance.**
   `AssertionError: p3.victory_points 1 != recomputed 0` — combat seed **14**.
   First traceback frame: `tests/engine/fuzz.py:924` (`_Probe.__call__`).
   `src/core/hooks/agendas_pax_3.py:378` calls `objectives.clear_public_scores`
   (`src/core/objectives.py:380-390`), which deletes `objectives.scored` entries while
   (by rule) keeping the victory points and writing no `point_sources` row, so
   `fuzz.recomputed_vp` can no longer reconstruct the point. The lost provenance (not the VP)
   is the bug; the recompute mirror should move the cleared points to the ledger, as it does
   for the Custodians token.

Generator quality (not failures): default candidates rejected in the samples —
`technology_ability` (Psychoarchaeology off-turn, 8x mixed), `agenda_abstain` (agenda with no
valid outcome), `action_card_play` (Hack two identical players), `strategy_primary_step`
(window already open).

Open questions: none blocking. Whether the 4 items above become separate tickets is the
orchestrator's call; all four need `src/**` work and are outside T-0184.

