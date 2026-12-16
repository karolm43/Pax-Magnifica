---
id: T-0620
title: Faction briefings - Prophecy of Kings, Keleres and Thunder's Edge factions
status: done
owner: scribe
scope: docs
created: 2026-12-15
---

## Goal

Every PoK, Keleres and Thunder's Edge faction has a briefing in the approved format, so every official faction a
player can draft has one.

## Context

- Same rules as T-0619 (format `docs/briefing/README.md`, sources and `rulings` check as in T-0616).
- Factions (asset `alias` -> ruling file): `argent` F_argent, `cabal` F_vuilraith, `empyrean` F_empyrean, `mahact`
  F_mahact, `nomad` F_nomad, `naaz` F_naaz_rokha, `titans` F_ul (`assets/data/factions/pok.json`); `keleres` (one
  file for `keleresm`/`keleresx`/`keleresa`, mention that the variant decides the home system and hero) F_keleres
  (`keleres.json`); `bastion` F_bastion, `deepwrought` F_deepwrought, `firmament` F_firmament (+ the PAX overlay
  `docs/rules_pax/F_firmament.md` only for PAX-specific points), `crimson` F_rebellion, `ralnel` F_ral_nel
  (`te_factions.json`).

## Steps

1. `+docs/briefing/<alias>.md` for the 13 entries above.
2. Guard green; `rulings` confirms every rule bullet.

## Done when

- 13 files pass `tests/test_faction_briefing.py`; `## Result` lists questioned bullets and fixes.

## QA

```bash
uv run pytest -q tests -k test_faction_briefing
```

## Out of scope

- Code, base factions (T-0619), DS factions (no `F_*.md` rulings yet - a later ticket).

## Decision

2026-12-16: the user writes the briefings themselves from `docs/briefing/drafts/`; no scribe work.

## Result

Superseded, not executed: the user writes the PoK / Keleres / Thunder's Edge briefings from `docs/briefing/drafts/`
(decision 2026-12-16). No files changed, no QA run.
