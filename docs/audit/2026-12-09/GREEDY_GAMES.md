# Greedy full-games audit: greedy vs greedy to 10 VP (T-0257)

Date: 2026-12-09. **Stopped by user decision** - the night had run too long. This report records
only what finished before the stop; the full audit was not run.

## Run

Timing run (official content, 6 players, 10 VP, 12-round cap, 6 workers):

```powershell
uv run python -m src.arena --bots "g1=greedy;g2=greedy" --games 2 --players 6 --vp 10 `
  --max-rounds 12 --jobs 6 --out fuzz_reports/greedy/_timing_official
```

- Started 07:56:06, killed 08:44:14 (48 min 8 s wall). 12 matches were queued (2 base seeds x
  6 seat rotations); the first 6 (base seed 1) finished, the second 6 were killed mid-game.
- Log kept at `fuzz_reports/greedy/official/timing_seed1_6p.log`.

| Content | Players | Base seed | Matches finished | Failed | Stalled | Invalid | Rounds | Steps | Wall time | Avg s/game |
|---|---|---|---|---|---|---|---|---|---|---|
| official | 6 | 1 | 6 of 6 | 0 | 0 | 0 | 9 | 1997 | 2888 s | ~2888 s (~48 min) |
| official | 6 | 2 | 0 of 6 | - | - | - | - | - | killed | - |
| pax | - | - | 0 | - | - | - | - | - | not started | - |

- Every finished match ended **with a real winner** (the engine ended the game at 10 VP, `reason
  winner`, not the round cap): g1 and g2 split the six seat rotations 3/3. So whole greedy games
  are playable start to finish at 6 players.
- Factions seated in base seed 1 (6 players, official, deterministic line-up):
  deepwrought, nomad, xxcha, cabal, titans, bastion.
- No invalid match, so there is no failure bundle and no replay to confirm.
- Per-match seconds could not be read exactly: the arena report is written only at the end and
  the run was killed first. The wall time of the 6-worker batch (all six matches ran
  concurrently and finished together, confirmed by the progress ETAs: elapsed ~2880 s) is the
  measured cost of one match, ~48 min.

### Cost finding (why the ticket's sizing does not fit)

One 6-player greedy match took ~48 min on 6 workers (1997 steps, 9 rounds, ~1.4 s per accepted
step for one match). The ticket's "~45 min per content set" therefore buys **one 6-player base
seed (6 matches) per content set**, not a 3/4/6-player split with faction rotation. Faction
rotation needs seeds 1..16 across player counts (the line-up samples implemented factions by
seed; seeds 1..16 x players 3/4/6 cover all 32), i.e. many hours per content set at this speed.

## NOT RUN

**NOT RUN: full greedy audit cut by user decision 2026-12-09.**

Sized command for a later run, per content set (fits the measured ~45 min budget - one 6-player
base seed):

```powershell
# official
uv run python -m src.arena --bots "g1=greedy;g2=greedy" --games 1 --players 6 --vp 10 `
  --max-rounds 12 --save-games --jobs 6 --out fuzz_reports/greedy/official

# pax
uv run python -m src.arena --bots "g1=greedy;g2=greedy" --games 1 --players 6 --vp 10 `
  --max-rounds 12 --save-games --jobs 6 --content pax --out fuzz_reports/greedy/pax
```

The full step-2 command (3/4/6 players, faction rotation, much longer than 45 min) would have
been, per content set:

```powershell
uv run python -m src.arena --bots "g1=greedy;g2=greedy" --games 16 --players 3 --vp 10 `
  --max-rounds 12 --save-games --jobs 6 --out fuzz_reports/greedy/official
uv run python -m src.arena --bots "g1=greedy;g2=greedy" --games 16 --players 4 --vp 10 `
  --max-rounds 12 --save-games --jobs 6 --out fuzz_reports/greedy/official
uv run python -m src.arena --bots "g1=greedy;g2=greedy" --games 16 --players 6 --vp 10 `
  --max-rounds 12 --save-games --jobs 6 --out fuzz_reports/greedy/official
# same three with --content pax --out fuzz_reports/greedy/pax
```

(`--factions` takes a fixed list of exactly `--players` ids, so it cannot rotate a pool; the
default per-seed random line-up is what rotates them, and seeds 1..16 cover every implemented
faction.)
