# T-0257 night audit run (2026-12-20)

Read-only audit: no change in `src/`, `tests/` or `frontend/`. The ticket was drafted for 2026-12-15; the run
happened on **2026-12-20** at HEAD `0ded71f9` (start 15:59, end 22:05) once all blocking fixes were committed.
Logs: `fuzz_reports/night_2026-12-20/` (timeline in `timeline.log`). Artefacts: `fuzz_reports/archive/`,
`fuzz_reports/full/2026-12-20T17-15-02/`, `fuzz_reports/greedy/official/{3p,4p}/`, `docs/audit/GATE.md`.

Outcome: 9 old dumps archived as passing, 3 obsolete PAX 1.0 dumps moved aside (needs the director's/user's
confirmation, see below), 3 old dumps killed at the 75-min cap; the full bot test found nothing (0 dumps); official
greedy 3p 6/6 valid with a winner, 4p 2/4 valid with 2 stalls at round 7 ACTION; gate row D stays RED.

Every replayable failing game has a replay command below (the three `pax-1.0` dumps cannot be replayed on this build).

## Phase 1 - old dumps replay (15:59:34-17:14:38, cap 75 min, 6 parallel)

15 dumps replayed: the ticket's 7 plus 8 newer PAX dumps from 2026-12-18/19. Command per dump:

```bash
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/<set>/<file>.json --out fuzz_reports/night_2026-12-20/replay
```

Pass/fail was read from the `OK seed=...` summary lines in `replay_*.out.log`; PowerShell `Start-Process` did not
report exit codes.

### Archived as passing (9)

Moved to `fuzz_reports/archive/stale_2026-12-09/{official,pax}/`. All finished in 8 or 9 rounds (average 8.8).

| Dump | Players | Round | Steps | Seconds |
|---|---|---|---|---|
| official `fuzz_agenda_seed53` | 4 | 9 | 1345 | 926.6 |
| official `fuzz_cards_seed12` | 6 | 9 | 1609 | 2424.5 |
| official `fuzz_siege_seed13` | 5 | 8 | 1769 | 2218.2 |
| pax `fuzz_combat_seed24` | 6 | 8 | 1699 | 2610.9 |
| pax `fuzz_combat_seed87` | 4 | 9 | 1451 | 1163.1 |
| pax `fuzz_late_seed84` | 5 | 9 | 1773 | 2034.3 |
| pax `fuzz_mixed_seed2` | 3 | 9 | 741 | 416.4 |
| pax `fuzz_mixed_seed37` | 3 | 9 | 1481 | 1303.7 |
| pax `fuzz_mixed_seed44` | 6 | 9 | 1401 | 2211.4 |

### Cannot replay - obsolete content set (3)

PAX `fuzz_agenda_seed60`, `fuzz_combat_seed45`, `fuzz_mixed_seed16` (all three from the ticket's list) fail
immediately with `VariantConfigError: Unknown content set 'pax-1.0'; this build supports 'official' and 'pax-1.1'`
(`src/core/variants.py:621`, via `tests/engine/fuzz.py:149 content_set_of`).

They were moved to `fuzz_reports/archive/obsolete_pax-1.0/` by orchestrator decision (not in the ticket) - flag for
the director/user: the dumps pre-date the `pax-1.0` -> `pax-1.1` rename and cannot be replayed on this build. Either
remap them in a ticket or close them.

### Killed at the cap, left in place (3)

No output was written before the cap, so their cause on this HEAD is unknown; the stored failure is from the dump
(gate row D). Replay commands:

| Dump | Stored failure in the dump | Replay command |
|---|---|---|
| official `fuzz_mixed_seed65` | stall r7 AGENDA, `REACTION` queue p1,p2,p4 | `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_mixed_seed65.json` |
| pax `fuzz_mixed_seed58` | stall r5 ACTION, active p2, strategy initiative 1 owner p2 `distribute` | `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_mixed_seed58.json` |
| pax `fuzz_siege_seed83` | `AssertionError`: illegal `bad_target` (`invasion_bombard_assign`), core rejected, HTTP 200 | `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_siege_seed83.json` |

These three had not finished at 17:14:38; they are the only dumps left in `fuzz_reports/official/` and
`fuzz_reports/pax/`.

## Phase 2 - full bot test (17:15:02-20:38:45)

Replaced the ticket's corpus (step 2) and fresh-seed (step 4) phases, per the QUEUE notes on T-0737 / Block 91.
One command:

```bash
uv run python scripts/full_bot_test.py --jobs 8 --cap-saves 60 --cap-deep 120 --cap-fresh 60 --cap-api 15
```

Wrapper exit 0 (capped phases exit 1 by design). Phase table (from
`fuzz_reports/full/2026-12-20T17-15-02/SUMMARY.md`):

| Phase | Status | Games | Steps | New seen | Note |
|---|---|---|---|---|---|
| saves | capped | 9 | 3222 | 114 | 4 arena commands (official/PAX 3p/4p, `greedy;novelty=greedy:explore=0.3,novelty=1`, `--max-rounds 4`); each hit its 900 s per-command cap (4-round matches take ~15 min each) |
| deep | done | 47 | 17512 | 337 | `--from-saves --from-round 3`, seats `greedy,greedy:explore=0.3,novelty=1,random,catalog`, roundtrip every 5, reload every 25, `--components --dump-windows` |
| fresh | capped | 38 | 16940 | 0 | official `--games 20 --seed 1001` and PAX `--games 20 --seed 2001`, 4 rounds, `--illegal 0.1`, seats `catalog,random`; each half hit its 1800 s cap |
| api | capped | - | - | - | `tests/test_api_double_submit.py`: 6 passed in 9.18 s (exit 0); `scripts/api_schema_fuzz.py --minutes 14.75` hit the cap (887 s, log empty) |

- Failures: none. 0 dumps in any phase, "Distinct findings: no findings".
- Winner / average rounds: not applicable - fuzz games run a fixed round count (4 in fresh and saves, 3 to 7 in
  deep) and do not play to a victory.
- Components: 630 of 744 never fired in the night's seen file (114 fired). By category: `action_cards` 106,
  `leaders` 88, `explores` 80, `technologies` 76, `units` 73, `abilities` 67, `agendas` 43, `promissory_notes` 29,
  `breakthroughs` 25, `relics` 24, `planets` 14, `unlocks` 5. Full list in `SUMMARY.md` ("Components never used").
- Window dump for the designer lane: 88 official and 99 PAX saved games under
  `fuzz_reports/full/2026-12-20T17-15-02/deep/windows/{official,pax}/index.json`.

## Phase 3 - greedy full games to 10 VP (20:39:05-22:05:00)

Contestants `--bots "greedy;explorer=greedy:explore=0.3"` (Block 90 note), official content only. PAX greedy was
skipped: v1 release scope is official-only (PAX is informational) and the night had no time left.

```bash
# 3p, 20:39:05-21:16:06 (37 min), exit 0
uv run python -m src.arena --bots "greedy;explorer=greedy:explore=0.3" --content official --players 3 --games 1 --seed 101 --vp 10 --max-rounds 12 --jobs 6 --save-games --out fuzz_reports/greedy/official/3p
# 4p, 21:16:06-22:05:00 (49 min), exit 1 (invalid matches)
uv run python -m src.arena --bots "greedy;explorer=greedy:explore=0.3" --content official --players 4 --games 1 --seed 201 --vp 10 --max-rounds 12 --jobs 8 --save-games --out fuzz_reports/greedy/official/4p
```

Logs: `fuzz_reports/night_2026-12-20/greedy_official_3p.log`, `greedy_official_4p.log`. Reports:
`fuzz_reports/greedy/official/3p/arena_1g3p_seed101_20261220-211605.json`,
`fuzz_reports/greedy/official/4p/arena_1g4p_seed201_20261220-220459.json`.

`--games 1` was used instead of the ticket's `--games 2` for both sizes (night time; see "Skipped and deviations").

### 3p - seed 101, 2 line-ups x 3 rotations (6 matches)

- Factions: firmament, nomad, xxcha.
- 6/6 valid, 6 ended by victory at round 9 (average rounds 9.0), steps 697-1113. Winners: greedy won 5 of 6
  matches, explorer 1.
- 0 fallbacks, 0 errors, 0 rejected offers.

### 4p - seed 201, 1 line-up x 4 rotations (4 matches)

- Factions: bastion, l1z1x, mentak, sardakk (seats in the failing matches: p1 bastion greedy, p2 sardakk explorer,
  p3 l1z1x greedy, p4 mentak explorer).
- 2/4 valid (rotations 1 and 3): 9 rounds, 1540 steps each, greedy won both valid matches.
  Ended by victory: 2, at the round cap: 0, invalid: 2.
- 2/4 invalid (rotations 0 and 2): stalled at round 7, phase ACTION, 976 steps, active p3 (l1z1x).

### Failures grouped by cause

**Cause 1 - stall at round 7 ACTION, 4p rotations 0 and 2 (2 matches, same line-up).** The two bundles have the same
state and last actions; only the seat rotation differs, so it is one cause. Detail from
`fuzz_reports/greedy/official/4p/failures/match_seed201-s0-r0.json`:

- `reason: stalled`, `traceback: null`. Waits: p2 (sardakk) `decide: making a required choice`; p1 (bastion)
  `decide: deciding whether to use an ability`.
- The waits are the bundle's `state.pending_offers`, both still open:
  - `of106`: p2 (sardakk), mandatory **N'orr Supremacy** (Sardakk breakthrough `sardakkbt`, `combat.won:after`,
    ctx: ground combat position 303 `lazulrex`, winner p2).
  - `of107`: p1 (bastion), optional **Dame Briar** (Bastion agent `leaders:bastionagent`, `unit.destroyed:after`,
    ctx: p3 infantry destroyed on `lazulrex`, `assigned: true`). Its `__deal` carries boost `bo105`, requester p3,
    owner p1, `accepted: false` - the same Dame Briar hook.
- Lead: a `REACTION` window was already open when p3's `table_open` / `boost_request` succeeded. The pending window
  (`pre_state.pending_window`) is `window_type: REACTION`, `queue: [p2]`, `cursor: 0`, `responded: []`, context
  `combat.won:after`; the last actions are p3 `battle_assign` (destroy 1 infantry), then p3 `table_open partner_id=p1`,
  then p3 `boost_request boost_id=bo105`. Both of the latter succeeded while that window was unanswered, and the
  game now sits with the window open and both offers pending. The ground combat on `lazulrex` (p3 attacker vs p2
  defender) had already reached `DONE` with winner p2.
- Replay (replays the match from seed 201 rotation 0 to the same stall, several minutes). The bundle JSON shows the
  waits immediately in `state.pending_offers`; rotation 2 is identical state. Not replayed in the night.

```bash
uv run python -m src.arena --replay fuzz_reports/greedy/official/4p/failures/match_seed201-s0-r0.json
```

**Cause 2 - algorithm problem, not a rules failure: explorer generated an illegal `offer_accept`.** The greedy
explorer contestant composed an offer acceptance rejected by the core engine:
`rejected generated offer_accept: Prerequisites not met for Fighter II: missing 1 biotic.` 6 rejected generated
offers in 4p (0 in 3p). The core refused each one, so no state was changed; this is a bot generator bug (Fighter II
prerequisite check), not a rules mismatch.

No exception, invariant or illegal-probe failures in phase 3 (or phase 2).

### Slowest decisions (arena reports)

| Report | Contestant | Decisions | Avg s | p95 s | Max s |
|---|---|---|---|---|---|
| 3p seed 101 | greedy | 2572 | 1.65 | 9.92 | 39.25 |
| 3p seed 101 | explorer | 3035 | 1.71 | 8.65 | 39.54 |
| 4p seed 201 | greedy | 2444 | 1.81 | 10.68 | 28.59 |
| 4p seed 201 | explorer | 2594 | 1.50 | 8.51 | 29.66 |

0 fallbacks and 0 errors for every contestant in both reports.

### Factions played in greedy (7 of 32 implemented)

firmament, nomad, xxcha (3p); bastion, l1z1x, mentak, sardakk (4p). The other 25 implemented factions played no
greedy match this night.

## Skipped and deviations

- Report date: the ticket's paths said `docs/audit/2026-12-15/`; the run and this report are 2026-12-20.
- Phase 2 replaced the ticket's corpus and fresh-seed steps with `scripts/full_bot_test.py` (QUEUE notes on T-0737),
  and phase 3 ran after it rather than in the ticket's step order.
- `--games 2` reduced to `--games 1` for 3p and 4p: the 3p command took 37 min and the 4p command 49 min.
- PAX greedy skipped (v1 release scope official-only; no night time left).
- 6-player games out of scope (user decision 2026-12-14).
- Old-dump replays: PowerShell `Start-Process` lost the exit codes; pass/fail was read from the `OK seed=` lines.
- 3 PAX `pax-1.0` dumps moved to `fuzz_reports/archive/obsolete_pax-1.0/` by orchestrator decision (not in the
  ticket) - director/user to confirm.
- The 3 dumps killed at the 75-min cap were not re-run; the 4p failure bundle was not replayed (its JSON shows the
  pending offers directly, and rotation 2 is the same state).

## Release gate

`uv run python -m src.audit.gate --write` regenerated `docs/audit/GATE.md` from the night's artefacts. Row D:

```
| D Game never stalls | 10 games, 2 failures; 1 undated failure dumps (1 stalls) | 9 games, 0 failures; 2 undated failure dumps (1 stalls) | 0 failures; at least one full official game and one 3-4 player game | fuzz_reports/official, fuzz_reports/pax, fuzz_reports/greedy (existing artefacts only) | 2026-12-20 | RED |
```

Rows A, B, C and E are GREEN; F (human playtest) was not run. Row D offenders now list the official 4p arena
report (`arena invalid 2`) and the three dumps left in `fuzz_reports/official/` and `fuzz_reports/pax/`.

## Next

- Director tickets the 4p stall: round 7 ACTION with a `REACTION` window open for p2 (`combat.won:after`, queue
  `[p2]`, `responded: []`) while p3's `table_open` and `boost_request` succeeded; two offers stay pending - `of106`
  p2 mandatory N'orr Supremacy (Sardakk breakthrough) and `of107` p1 optional Dame Briar (Bastion agent, the `bo105`
  hook). Replay command above.
- Director decides the 3 unfinished old dumps (official `fuzz_mixed_seed65`, pax `fuzz_mixed_seed58`,
  `fuzz_siege_seed83`): re-run their replay commands or read the stored bundles.
- Director/user confirm the 3 `pax-1.0` dumps moved to `fuzz_reports/archive/obsolete_pax-1.0/`.
- Optional bot ticket: the greedy explorer offer generator accepts offers whose prerequisites are not met (Fighter II,
  missing 1 biotic).
