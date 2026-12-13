---
id: T-0466
title: Rules summaries record the lobby house options and fix the initial speaker
status: done
owner: scribe
scope: rules
created: 2026-12-13
---

## Goal

Before the new lobby exposes its options, our rules summaries say which options are official and which are
the host's house rules (user decision 2026-12-13), and the initial speaker summary matches the ruling
(a random player, not seat 1).

## Context

- Rulings check 2026-12-13 (director session):
  - `docs/rules_tirules/R_victory_points.md:8` (10 VP) and `:12` (14 VP track side) are official.
    12 VP has no source.
  - `docs/rules_tirules/R_speaker.md:14`: "A random player gains the speaker token during setup before the
    game begins." `docs/rules/R24.md:21` says "at start = player 1", so R24 is the bug.
  - Faction choice: no tirules procedure. Random faction, a host-limited random pool and "draw two, pick one"
    are house options. Keleres constraint (official, `assets` Tribunii text + `C_events.md:57-59`): at least
    one of Argent / Mentak / Xxcha must stay unused for a Keleres seat.
  - Time limit (`docs/rules/R58.md:1-4`) and player undo (`docs/rules/R44.md:188-191`) are already marked
    as non-rule design features.
- User decisions 2026-12-13 (this session):
  - The host may set VP to 10, 12 or 14. Default 10. 12 is a house option.
  - The host may pick the first speaker seat or leave it Random. Default Random, which is the official rule.
  - The host may limit the random faction pool, and may turn on "draw two, pick one": each seat is dealt
    2 factions from the pool and picks one. Default off.
  - Undo policy: Everyone (default, today's behaviour) / Host only / Off. Off blocks player undo
    (`/undo/mine`) and move undo (`/tactical/undo-move`). The host's full history `/undo` stays available
    as a recovery tool.
  - Time limit presets on the existing chess clock: Off / Blitz 60 min + 30 s / Standard 120 min + 60 s /
    Relaxed 240 min + 120 s / Custom. Expiry still has no penalty (R58).

## Steps

1. `docs/rules/R24.md` — line 21: initial speaker = a random player (cite `R_speaker.md:14`). Add a
   "House option (user decision 2026-12-13)" line: the host may fix the first speaker seat in the lobby.
2. `docs/rules/R41.md` — next to line 25: 10 official, 14 official track side, 12 = house option
   (user decision 2026-12-13). VP target is a per-game setting chosen in the lobby.
3. `docs/rules/R28.md` — near lines 43-45: random pool limited by the host and "draw two, pick one" are
   house options. Keep the per-family rule (one Keleres) and the Keleres mentor constraint for any deal.
4. `docs/rules/R44.md` — near line 188: the undo policy (Everyone / Host only / Off) and what Off blocks.
5. `docs/rules/R58.md` — the four presets with their numbers; still no expiry penalty.

## Done when

- R24 no longer says "player 1" for the initial speaker and cites `R_speaker.md:14`.
- R41, R28, R44 and R58 each carry a dated "user decision 2026-12-13" line for their lobby option.
- No code changed.

## QA

```bash
uv run pytest -q tests/test_tickets.py
uv run pytest -q tests/test_ruling_coverage.py
```

## Out of scope

- Any code under `src/` or `frontend/`.
- `docs/rules_tirules/**` (authority, never edited here).

## Result

Done (docs only, no code changed):

- `docs/rules/R24.md`: initial speaker is now a random player, citing `R_speaker.md:14`; added the
  house option that the host may fix the first speaker seat in the lobby (default Random).
- `docs/rules/R41.md` (V1a): VP target is a per-game lobby setting (10 / 12 / 14, default 10);
  10 official (`R_victory_points.md:8`), 14 official track side (`R_victory_points.md:12`),
  12 a house option with no official source.
- `docs/rules/R28.md`: host-limited random faction pool and "draw two, pick one" (default off, each
  seat dealt 2 factions from the pool and picks one) recorded as house options; the per-family rule
  and the Keleres mentor constraint (`C_events.md:57-59`, at least one of Argent / Mentak / Xxcha
  unused for a Keleres seat) apply to any such deal.
- `docs/rules/R44.md`: undo policy Everyone (default) / Host only / Off; Off blocks `/undo/mine`
  and `/tactical/undo-move`, while the host's full history `/undo` stays as a recovery tool.
- `docs/rules/R58.md`: lobby time presets Off / Blitz 60 min + 30 s / Standard 120 min + 60 s /
  Relaxed 240 min + 120 s / Custom; expiry still has no penalty (58.4).

QA: `uv run pytest -q tests/test_tickets.py tests/test_ruling_coverage.py` — 16 passed.
Not committed (per ticket instructions).
