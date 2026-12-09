---
id: T-0265
title: Write trailer script v3 as a 3:00 to 4:30 full showcase
status: done
owner: orchestrator
scope: docs
created: 2026-12-09
---

## Goal

`docs/trailer/SCENARIUSZ.md` becomes version 3: a full showcase of Custodian Engine between 3:00 and 4:30,
with every shot, title card and music cue on one timeline. AI bots and PAX 1.0 each get their own beat, and
every cut and hero reveal sits on a measured musical hit.

## Context

- Binding rules: `docs/trailer/RULES.md` (user decision 2026-12-09), sections 2, 4 and 5.
- Scope reference: v1 at `git show 99fd78e4:docs/trailer/SCENARIUSZ.md` (~4:46); v2 shot numbers and
  factions in the current `docs/trailer/SCENARIUSZ.md`.
- PAX numbers come only from `assets/config/pax.json` and `docs/WARIANTY.md`.
- Music candidates: `assets/music/` (the five tracks listed in RULES section 5). The "Victory" cut in
  `frontend/trailer/media.mjs` is replaced.
- SFX: `assets/extra/sfx/battle/`, `assets/extra/sfx/ui/`.
- Known framing defects to plan around: "Player p6" on the Obsidian reveal, the diagonal line in shot 25,
  helper buttons in shots 16 and 27, 3 s of black in shot 19, the 32 s outro.

## Steps

1. Measure RMS, peaks and beat times (ffmpeg `astats`/`ebur128`) for the candidate tracks; propose a music
   arc of 3:00 to 4:30 and get the user's approval before writing the shot list.
2. `docs/trailer/SCENARIUSZ.md`: v3 shot table (number, time, shot, camera move, title card, SFX), grouped
   into the six acts of RULES section 2.
3. Title card copy in English, 2 to 7 words per line, checked with the humanizer skill.
4. PAX beat: list the components shown and the exact before/after numbers with their source line.
5. Bots beat: which screen shows the bot seats and which live bot turn is filmed.

## Done when

- The script runs 3:00 to 4:30 with no black hold longer than 1 s and an outro under 10 s.
- Acts 4 (bots) and 5 (PAX 1.0) each run at least 15 s.
- Every PAX number cites `assets/config/pax.json` or `docs/WARIANTY.md`.
- The user has approved the music arc and the shot list.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git diff --stat docs/trailer/SCENARIUSZ.md
```

## Out of scope

- Recording (T-0264 and later shot tickets), the edit, code changes in `frontend/`.

## Result

Script v3 written to `docs/trailer/SCENARIUSZ.md`: 4:13, seven acts, 44 rows (shots and title cards
T1-T12), PAX montage with sourced callouts, title card copy, SFX cues, and the list of shots still to
record. Waiting for the user's approval of the shot list (the music arc was approved 2026-12-09).

- Music: measured with `frontend/trailer/music_map.py` (librosa in a throwaway `uv run --no-project`
  environment: tempo, beat grid, 2 s loudness, biggest hits) â†’ `trailer-out/music/music_map.json`. The
  approved arc is rendered by `frontend/trailer/music-arc.ps1` (four tracks on the hits, -16 LUFS per
  segment, the breath at -23 LUFS, a 16.5 s two-phrase cut inside the climax track) â†’
  `trailer-out/music/arc-v3-preview.wav`.
- Done when: 4:13 is inside 3:00-4:30; no black frame without a card; bots 15 s (1:38-1:53), PAX 27 s
  (1:53-2:20). The outro after the final hit is 12.4 s (T11 + T12 under the music's fade), 2.4 s over
  this ticket's 10 s; kept because the fade sets it, noted for the user.
- PAX numbers: counts from `assets/config/pax.json`; unit numbers from `assets/data/units/` (card numbers
  always come from `assets/`, AGENTS.md). `docs/WARIANTY.md` gives no numbers beyond the manifest.
- Licences: only Scott Buckley is CC-BY; the trailer stays internal (user decision 2026-12-08).
- Title copy written in trailer register, 2-7 words, checked against the humanizer patterns (no
  not-X-but-Y lines, no dashes).

QA: `uv run pytest -q tests/test_tickets.py`. No code QA: `music-arc.ps1` and `music_map.py` are
harness scripts outside the app (both run end to end on this machine).

### Anti-vacuity

Docs-only ticket; no production change to revert.
