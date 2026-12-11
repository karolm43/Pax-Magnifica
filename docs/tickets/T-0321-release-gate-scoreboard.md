---
id: T-0321
title: Release gate scoreboard - one command writes docs/audit/GATE.md with the six readiness numbers
status: done
owner: builder
scope: mixed
created: 2026-12-11
---

## Goal

One command shows how far the application is from "tested, every card matches its text and can be played": six
rows, official and PAX side by side, each with a target of zero and the date it was last measured. Red rows
list their top offenders, so the next fix tickets are written from the table instead of the user planning every
step by hand (user decision 2026-12-11).

## Context

- The six rows (director plan accepted by the user 2026-12-11):
  - **A Content** - action-card aliases from disabled sources outside `assets/`:
    `src/audit/card_sources.find_leaks` minus `ALLOWED` (T-0319). Target 0.
  - **B Card does what the text says** - compliance sweep: `src/audit/compliance_sweep.py` `collect(registry) ->
    Sweep` (`:882`), `Sweep.severity` / `by_category` / `.of()` (`:229-256`), report paths `:102-106`; see how its
    `__main__` (`:1329-1356`) builds the official and PAX registries and reuse that. Rows: `broken`, `untested`.
    Target 0 each.
  - **C Playable before the window closes** - `src/audit/action_card_windows.analyse_all()` (`:639`) and
    `src/audit/component_windows.analyse_all()` (`:712`); count classes `slips` and `unreachable` per content set
    (the class field is `klass`, see `action_card_windows.py:726`). Target 0.
  - **D Game never stalls** - reads existing artefacts only, never runs games: fuzz bundles in
    `fuzz_reports/official/` and `fuzz_reports/pax/` (written by `tests/engine/fuzz.py:1744,1812,2074`,
    `GameResult.failure` at `:404-434`) and arena reports in `fuzz_reports/greedy/**` (`src/arena/report.py`
    `report_dict` `:435`, `"summary"` `:441`). Show games, failures, stalls, newest artefact date; no artefact =
    `not run`. Target: failures 0, plus at least one full PAX game and one 3-4 player game.
  - **E Decision windows look right** and **F Human playtest** - manual rows from
    `+docs/audit/gate_manual.json` (`{"windows": {"date", "open_findings", "report"}, "playtest": {"date",
    "open_findings", "report"}}`), initially `null` = `not run`. The orchestrator fills `windows` after T-0294,
    the user fills `playtest`.
- `fuzz_reports/` is git-ignored and may be missing; the gate must still render. The gate never starts a fuzz,
  arena or Playwright run (they take 48-98 min each, `docs/audit/2026-12-09/FUZZ_*.md`, `GREEDY_GAMES.md`).
- Audit modules may read files and mtimes; `src/core/` rules on time do not apply to `src/audit/`, but inject the
  "generated on" date as a parameter so tests are deterministic.
- `docs/audit/2026-12-09/SUMMARY.md` was hand-written (T-0259); this ticket replaces that habit with a generated
  file. Do not edit the 2026-12-09 reports.

## Steps

1. `+src/audit/gate.py` - `collect(root: Path, fuzz_dir: Path) -> Gate` (pure data: one `Row` per letter with
   official / PAX numbers, target, source, last-measured date, `red: bool`, `offenders: list[str]` capped at 20,
   e.g. `component id - class` for B and C, `path:line alias` for A, failing seed for D);
   `render_markdown(gate, generated_on: date) -> str`; CLI `uv run python -m src.audit.gate` prints the table,
   `--write` writes `docs/audit/GATE.md`. Expose a small `counts()` helper in `action_card_windows.py` /
   `component_windows.py` only if counting inline is not possible from `analyse_all()`; otherwise do not touch
   those modules.
2. `+docs/audit/gate_manual.json` - the two manual rows, both `null`.
3. `+docs/audit/GATE.md` - generated with `--write` at the end (A should read 0 after T-0319; D reads whatever
   artefacts exist on the machine, `not run` otherwise).
4. `+tests/test_gate.py` - six rows always present; missing `fuzz_dir` -> D is `not run`; a fixture fuzz bundle in
   `tmp_path` with one failed game -> D shows 1 failure and is red; a planted leak tree -> A is red with the
   `path:line alias` offender; `gate_manual.json` with `open_findings: 0` -> E green. Keep B/C tests fast (reuse
   the registry once per module, `scope="module"` fixture).
5. `AGENTS.md` (Commands, "Data audit" bullet) and `docs/tickets/README.md` (new short "Release gate" section):
   "Run `uv run python -m src.audit.gate --write`; the director writes fix tickets from the red rows of
   `docs/audit/GATE.md`; slow rows (D, E, F) are refreshed by their own runs (T-0257, T-0294, the user's game)."

## Done when

- `uv run python -m src.audit.gate` prints six rows for official and PAX in under 2 minutes without `fuzz_reports/`.
- `docs/audit/GATE.md` exists, generated, with the date, the targets and the top offenders of every red row.
- `tests/test_gate.py` green; Anti-vacuity: forcing `find_leaks` to return one leak turns row A red in the test.
- `tests/test_tickets.py` green after the README edit.

## QA

```bash
uv run python -m src.audit.gate
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_gate.py tests/test_action_card_windows.py tests/test_component_windows.py tests/test_tickets.py
uv run pytest -q tests -k "card_source_guard"
uv run ruff check src/audit/gate.py tests/test_gate.py
uv run mypy src/audit/gate.py tests/test_gate.py
```

## Out of scope

- Running fuzz, arena or the Playwright window sweep; editing `tests/engine/**`, `src/arena/**`, `frontend/**`.
- Fixing anything the gate reports (the director writes those tickets from `GATE.md`).
- `docs/audit/2026-12-09/**`, `docs/audit/2026-12-10/**` reports.

## Result

Changed files: `+src/audit/gate.py`, `+tests/test_gate.py`, `+docs/audit/GATE.md` (generated),
`+docs/audit/gate_manual.json` (both rows `null`), `AGENTS.md` (release-gate bullet),
`docs/tickets/README.md` (Release gate section). Inline counting from `analyse_all()` worked
(`Window.klass`), so `action_card_windows.py` / `component_windows.py` were NOT touched.
`card_sources.py` was import-only (no edit). The gate never runs fuzz/arena/Playwright: row D
reads `fuzz_reports/official|pax/*.json` bundles plus `fuzz_reports/greedy/**/*.json` arena
summaries only; the generated-on date is injected into `render_markdown(gate, generated_on)`.

Row values in the generated `docs/audit/GATE.md` (2026-12-11):
A Content RED 2 / 2 (both offenders are the parallel builders' uncommitted
`src/audit/text_vs_code.py:77` and `tests/test_text_vs_code_results.py:16`, alias `audit`;
gate.py/test_gate.py themselves are leak-clean) |
B broken 0, untested 157 official / broken 0, untested 175 PAX, RED |
C slips 19, unreachable 2 official / slips 18, unreachable 2 PAX, RED |
D official 8 games, 8 failures, 7 stalls / PAX 6 games, 6 failures, 2 stalls, measured
2026-12-09, RED | E/F not run (manual JSON nulls), not run.

QA (exact commands):
- `uv run python -m src.audit.gate` - prints six rows, exit 0 (~51 s measured; first cold run 111 s, under 2 min).
- `uv run python -m src.audit.gate --write` - wrote `docs/audit/GATE.md`, exit 0.
- `uv run pytest -q tests/test_gate.py tests/test_action_card_windows.py tests/test_component_windows.py tests/test_tickets.py` - 58 passed (541 s).
- `uv run pytest -q tests -k "card_source_guard"` - 1 failed, 3 passed: the only failure is the
  parallel-tree leak above (`text_vs_code.py:77`, `test_text_vs_code_results.py:16`), not this ticket's files.
- `uv run ruff check src/audit/gate.py tests/test_gate.py` - no issues.
- `uv run mypy src/audit/gate.py tests/test_gate.py` - no issues.

Skipped: nothing in the ticket's QA list. The `card_source_guard` failure is out of scope to fix
(parallel T-0326/T-0327 files; `card_sources.py` is import-only for T-0320) - it will clear when
those files land an `ALLOWED` entry or split the literal.

### Anti-vacuity

Temporarily replaced the `find_leaks` filter line in `_content_row` with `leaks = []` and ran
`uv run pytest -q tests/test_gate.py -k "planted or forced"`: both failed with
`AssertionError: assert False` on `row.red` (tests/test_gate.py:123 and :140).
Restored the line; the same command then passed (2 passed). The planted-leak test writes a real
disabled alias into a `tmp_path` tree (alias built by concatenation so this test file is itself
leak-clean); the forced test monkeypatches `gate.find_leaks` to return one `Leak`.
