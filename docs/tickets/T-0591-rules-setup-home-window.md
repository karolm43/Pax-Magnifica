---
id: T-0591
title: Rules summaries for the new setup window - home placement, starting tech in game, auto Custodians and reveal
status: done
owner: scribe
scope: rules
created: 2026-12-14
---

## Goal

`docs/rules/` states, before any code, how setup works after the user's 2026-12-14 decisions, so T-0592..T-0596 build
from a written source: one setup screen where each player picks starting technologies (when their sheet says
"choose"), places their starting ground forces and structures on home-system planets, and keeps 1 of 2 secret
objectives; then the Custodians token is placed and two Stage I objectives are revealed automatically.

## Context

- User decisions 2026-12-14 (director session, answers to three questions; final):
  1. **Placement:** in the setup window each player moves their starting infantry, mechs and structures between the
     planets of their home system; pre-filled with the faction-data default (`startingFleet` suffixes, R02 §2c).
     Limits: max 1 space dock and 2 PDS per planet (`docs/rules_tirules/R_structures.md:10-16`, `R_pds.md:12`,
     `R_space_dock.md:12`); ground forces unlimited per planet (`R_ground_forces.md:10-12`); ships always in space;
     Saar Floating Factory in space (`R_structures.md:11`, R62 §62.14 `:195`). Bots keep the default.
     No repo source gives the player this choice (rulings report 2026-12-14) - it is a **user decision**; write it as
     such.
  2. **Starting technologies with a choice** (Winnu, Argent, TE factions, PAX factions with `startingTechOptions`) are
     chosen in the game's setup window, no longer in the lobby. Deferred factions (Keleres, Deepwrought) stay at the end
     of setup as now (R16 16a, R62 §62.25/62.26).
  3. **Custodians token** is placed automatically (no speaker click); the **two Stage I objectives** are revealed
     automatically once every player is ready (the speaker's reveal, R_objective_cards, done by the engine); then the
     strategy phase starts.
- Gaps found by the rulings check 2026-12-14 (fix here):
  - `docs/rules/R26.md:9-10` says structures are "EXCLUSIVELY on a PLANET ... never in space" with no Saar exception -
    contradicts `R_structures.md:11` / `R62.md:195`; R26 is the bug.
  - `docs/rules/R16.md:11-18` faction table lists only the official/TE choosers; PAX factions with
    `startingTechOptions` exist (e.g. `assets/data/factions/theodisi_factions.json:12-16,58-62`) - say the table is
    generated from `assets/` data, or list them.
  - R45 has no setup step order for placement / tech choice.
- Setup today: R45 §45.1-45.3 (`docs/rules/R45.md:1-27`), R02 §2c (`docs/rules/R02.md:155-195`), R16 (`:20-22`,
  `:35-48`).

## Steps

1. `docs/rules/R45.md` - new §45.4 "Setup window (user decision 2026-12-14)": stage order (HOME + SECRETS together on
   one screen, simultaneous; each player Ready; then Custodians auto + 2 Stage I auto-revealed; then deferred techs
   and the strategy phase), placement limits as above, bots keep defaults, host "Skip setup" keeps defaults; mark
   §45.3 lines about `/setup/custodians` and speaker-only reveal as superseded.
2. `docs/rules/R02.md` §2c (`:185-195`) - the `startingFleet` suffix is the **default** placement, editable in the
   setup window (R45 §45.4).
3. `docs/rules/R16.md` (`:20-22`) - the choice is made in the setup window (R45 §45.4), not in the new-game request
   from the lobby (the request field stays for tests/bots/lab); fix the table note for PAX choosers.
4. `docs/rules/R26.md:9-10` - add the Saar Floating Factory exception (space area).

## Done when

- R45/R02/R16/R26 describe the decisions with "(user decision 2026-12-14)"; no rules text contradicts the Saar ruling.

## QA

```bash
uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
rg -n "user decision 2026-12-14" docs/rules/R45.md docs/rules/R02.md docs/rules/R16.md
```

## Out of scope

- Code, `docs/rules_tirules/`, other R sections.

## Result

- `docs/rules/R45.md:29-45` — new §45.4 "Setup window (user decision 2026-12-14)": HOME + SECRETS on one screen
  (simultaneous), per-player Ready, auto Custodians token on Mecatol Rex, auto reveal of the two Stage I objectives
  (`R_objective_cards.md:32-33`), deferred techs (§16a, R62 §62.25/62.26), then the strategy phase. Placement limits
  cited from `R_structures.md:11,14-16`, `R_pds.md:12`, `R_space_dock.md:12`, `R_ground_forces.md:12`; Saar
  Floating Factory in space (`R_structures.md:11`, R62 §62.14). Bots and host "Skip setup" keep defaults.
  `R45.md:20` — `/setup/custodians` and speaker-only reveal marked superseded.
- `docs/rules/R02.md:187-190` — `startingFleet` suffixes are the default placement, editable in the setup window
  (R45 §45.4, user decision 2026-12-14).
- `docs/rules/R16.md:20-24` — table note: enabled-source factions only; PAX/variant sources also carry
  `startingTechOptions` (e.g. `theodisi_factions.json:12-16,58-62`). `R16.md:25-29` — choice moved to the setup
  window (R45 §45.4, user decision 2026-12-14); new-game `starting_tech` field kept for tests/bots/lab.
- `docs/rules/R26.md:11-12` — Saar Floating Factory exception (space area) added, citing `R_structures.md:11`,
  `R_space_dock.md:14`, R62 §62.14.
- QA: `uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py` → 16 passed;
  `rg -n "user decision 2026-12-14" docs/rules/R45.md docs/rules/R02.md docs/rules/R16.md` → R45:20, R45:29,
  R02:189, R16:27. Skipped: none (docs-only; backend QA run as required by the ticket).

### Attempt 2 — reviewer nits (docs only)

- `docs/rules/R45.md:27` — the §45.3 UI line ("Custodians/reveal stages can only be clicked by the speaker")
  marked superseded by §45.4 (user decision 2026-12-14).
- `docs/rules/R45.md:30` — the §45.4 "not from tirules or the repo" line reworded to carry the exact phrase
  "(user decision 2026-12-14)" and marked as an assumption.
- `docs/rules/R45.md:40` — ships-in-space now cites `R26.md:8`.
- `docs/rules/R45.md:41` and `docs/rules/R26.md:12` — placement cites `R_structures.md:11`, `R_space_dock.md:12`,
  `R62.md:195`; dropped `R_space_dock.md:14` (blockade ruling, not a placement source).
- `docs/rules/R26.md:10` — "(except the Saar Floating Factory, below)" pointer added to the structures line.
- `docs/rules/R16.md:20-27` and `docs/rules/R45.md:43` — corrected: no PAX faction (Absol + Black Spectrum +
  sigma, `assets/config/pax.json`) declares `startingTechOptions`; the choosers outside the enabled sources are
  theodisi, beans, blue_reverie, ds, endlesst and gamma (`rg -l startingTechOptions assets/data/factions`).
- `docs/rules/R45.md:44` — added legacy saves line: games saved before this change keep their old setup stages
  (`SECRETS|CUSTODIANS|OBJECTIVES`), marked ⚠️ ASSUMPTION, implementation in T-0592.
- QA: `uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py` → 16 passed. Skipped: none.
