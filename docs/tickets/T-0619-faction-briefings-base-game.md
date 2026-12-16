---
id: T-0619
title: Faction briefings - the other 14 base-game factions
status: blocked
owner: scribe
scope: docs
created: 2026-12-15
---

## Goal

Every base-game faction has a briefing in the format and tone the user approved on the pilot (T-0616).

## Context

- Format, sources and rules: `docs/briefing/README.md` (T-0615) and the pilot ticket T-0616 (same source order, same
  `rulings` check of every rule bullet). Apply any change the user asks for on the pilot.
- Factions (asset `alias` -> ruling file): `arborec` F_arborec, `jolnar` F_jol_nar, `l1z1x` F_lizix, `letnev`
  F_letnev, `mentak` F_mentak, `muaat` F_muaat, `naalu` F_naalu, `saar` F_saar, `sardakk` F_norr, `sol` F_sol,
  `winnu` F_winnu, `xxcha` F_xxcha, `yin` F_yin, `yssaril` F_yssaril. Data: `assets/data/factions/base.json`.

## Steps

1. `+docs/briefing/<alias>.md` for the 14 factions above.
2. Guard green; `rulings` confirms every rule bullet; fix any bullet that says more than its ruling.

## Done when

- 14 files pass `tests/test_faction_briefing.py`; `## Result` lists any rule bullet `rulings` questioned and the fix.

## QA

```bash
uv run pytest -q tests -k test_faction_briefing
```

## Out of scope

- Code, PoK / Keleres / Thunder's Edge factions (T-0620), DS factions.

## Question

Does the user approve the pilot briefings (T-0616: `docs/briefing/ghost.md`, `hacan.md`, `nekro.md`) - format,
length and tone? Options: approve as-is / approve with changes (list them) / rework the format first.

## Decision

2026-12-16: the user writes the briefings himself from docs/briefing/drafts/; no scribe work.
