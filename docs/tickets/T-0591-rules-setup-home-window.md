---
id: T-0591
title: Rules summaries for the new setup window - home placement, starting tech in game, auto Custodians and reveal
status: open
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
