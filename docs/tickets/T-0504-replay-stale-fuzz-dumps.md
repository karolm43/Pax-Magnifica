---
id: T-0504
title: Replay the 14 old fuzz failure dumps on today's code and archive the fixed ones
status: done
owner: orchestrator
scope: backend
created: 2026-12-14
---

## Goal

The release gate row D ("Game never stalls") is red with 14 failure dumps (9 stalls, 5 illegal states) written on
2026-12-09, before the stall fixes of blocks 70-78. The same evening the fuzz corpus passed 31/31 (T-0257 Attempt 2),
so most of them are probably stale. The user needs to know which stalls are still real. This ticket replays each
dump on today's HEAD, moves the ones that now finish into an archive folder, and reports the ones that still fail
with a replay command, so the director can write fix tickets for real stalls only.

## Context

- Dumps: `fuzz_reports/official/*.json` (8: seeds agenda53, cards12, cards40, cards5, mixed65, random15, random8,
  siege13) and `fuzz_reports/pax/*.json` (6: agenda32, agenda4, agenda60, combat45, mixed16, random78). Causes are
  listed under "D Game never stalls - top offenders" in `docs/audit/GATE.md`.
- Replay a dump: `uv run python -m tests.engine.fuzz --replay-file <dump.json>` (re-runs the seed with the stored
  arguments, `docs/bot/FUZZER.md:118`, `:177`). Exit 0 = the game finished without an invariant failure.
- The gate scans only `fuzz_reports/official`, `fuzz_reports/pax`, `fuzz_reports/greedy` (`src/audit/gate.py`
  `_fuzz_row`); a dump moved to `fuzz_reports/archive/` no longer counts. `fuzz_reports/` is git-ignored - nothing
  to commit there.
- Earlier replays: `fuzz_reports/replay2/` and `fuzz_reports/replay_pax/` (2026-12-09 morning) - do not reuse their
  verdicts; code has changed since.
- Run alone on the CPU (no window sweep, playtest or pytest -n in parallel), `--jobs` not needed (14 single games).

## Steps

1. For each of the 14 dumps run `--replay-file` on HEAD; record exit code, final round/phase, and on failure the
   invariant message or the stall window (`window_type`, queue) with `file:line` from the traceback.
2. Move every dump whose replay passed to `fuzz_reports/archive/stale_2026-12-09/<official|pax>/`.
3. `+docs/audit/2026-12-14/STALE_DUMPS.md` - table: dump | original cause | replay result on `<HEAD sha>` |
   still failing? | replay command. One section "Still failing" with the full details of each, for the director.
4. `uv run python -m src.audit.gate --write`; commit `docs/audit/GATE.md` and the report.

## Done when

- All 14 dumps replayed on today's HEAD; the report names every one with its verdict.
- Only still-failing dumps remain in `fuzz_reports/official` / `fuzz_reports/pax`; GATE row D lists only those
  (plus the "no full PAX game / no 3-4 player game" coverage notes, which T-0257 clears).
- No change in `src/`, `tests/`, `frontend/`.

## QA

```bash
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_tickets.py tests/test_gate.py
```

## Out of scope

- Fixing any stall (director writes tickets from "Still failing").
- The greedy full games and the fuzz corpus (T-0257).

## Result

- Replayed all 14 dumps on `cf077dcd` (engine code identical through `c253415a`), one at a time, CPU alone.
- 7 pass (original cause fixed) and were moved to `fuzz_reports/archive/stale_2026-12-09/<official|pax>/`.
- 7 still fail, none with the original cause: R1 `KeyError: 'neutral'` in AFB from T-0448's direct `assail_modifier`
  call (4 dumps; Assail is evaluated for the neutral side, which can never own or be the target of a plot), R2 a
  `held_release` illegal probe that flips `reaction_prefs.responded` (2), R3 `space_cannon.py:1276` assert in the
  destruction continuation (1). Details and replay commands: `docs/audit/2026-12-14/STALE_DUMPS.md`.
- `docs/audit/GATE.md` regenerated: row D = 4 official + 3 PAX dumps. Its offender lines still quote the dumps'
  original 2026-12-09 failure text; the current causes are in STALE_DUMPS.md.
