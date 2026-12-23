---
id: T-0854
title: Import the user's chosen CC0 interface sounds into the game and commit them
status: done
owner: orchestrator
scope: mixed
created: 2026-12-21
---

## Goal

The interface sounds the user picked on `/dev/sounds` become the game's own: each chosen file is copied into
`assets/extra/sfx/ui/` at its role's loudness, its licence source is recorded, and every player hears them without
the dev audition override.

## Context

- Spec: `docs/plans/ui-sound-samples.md` (U3, U4, U6).
- Needs T-0851 (`scripts/ui_sounds.py import`), T-0852 (file playback), T-0853 (the user's "Copy mapping").
- `assets/extra/` is tracked in git (`.gitignore:76`); `ui_candidates/` is not.

## Steps

1. `+docs/plans/ui-sound-mapping.json` - the JSON the user pasted, unchanged.
2. Run `uv run python -m scripts.ui_sounds import docs/plans/ui-sound-mapping.json`.
3. Check `assets/extra/sfx/ui/`: one file (or `-N` variants) per mapped role plus `LICENSES.md` naming every
   source as CC0.
4. Ask the user to clear the audition (`/dev/sounds` "Clear all") and play a game turn; their verdict decides.
5. Commit the new `assets/extra/sfx/ui/*` files, `LICENSES.md` and the mapping JSON.

## Done when

- A fresh dev server without audition plays the chosen files (network tab: `/static/extra/sfx/ui/...`).
- Roles left out of the mapping still play their synth recipe.
- The user approves the sound by ear.

## QA

```bash
uv run pytest -q tests/test_audio.py
uv run python -m scripts.ui_sounds --help
git status --short assets/extra/sfx
```

## Out of scope

- Code changes; any defect goes back to T-0851 / T-0852 / T-0853 as a new ticket.
- Candidate files that were not chosen (they stay git-ignored).

## Question history

Which files go to which role? Paste the "Copy mapping" JSON from `/dev/sounds` (T-0853), for example
`{"click": ["kenney-ui-audio/click1.ogg"], "hover": ["sfxmint-soft/hover.ogg"]}`. Options: a full mapping; a
partial mapping (unmapped roles keep the synth); or reject all candidates (close this ticket, look for other
packs).

Update 2026-12-22: waits for the user's choice from the sets built in T-0870, battle included. The director then rewrites
this ticket: Sonniss files must not enter this public repository, so they need a git-ignored folder that ships in the
game build only.

Parked (user decision 2026-12-23): the sets C1, C2 and C3 are rejected, interface and battle; the current sounds stay and the
subject comes back later. For that round: the user wants plain, delicate interface sounds as on tionline.app or in simple
games, no sci-fi and no random objects on button clicks. SFXMint "Soft UI" and Softline (The Cooked Works) were offered by
link and rejected as too sharp. The question to answer then: which sound character, judged on a few samples before anything is built.

Deferred (user decision 2026-12-21): none of the current candidates (Kenney UI Audio) is good enough. The ticket
stays blocked until new candidate packs are found; the game keeps the synth UI sounds meanwhile.

## Result

Closed, nothing imported (queue clean-up, user decision 2026-12-23). The user rejected every candidate set; the current
sounds stay. The direction for a later round is written in the question history above and starts with a new ticket.

That ticket is T-0894: later the same day the user chose our own sounds, rendered from code and judged by ear on a small
audition page.
