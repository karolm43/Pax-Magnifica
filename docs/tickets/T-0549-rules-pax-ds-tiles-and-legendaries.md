---
id: T-0549
title: Rules - PAX adds the Discordant Stars map tiles d100-d123 and their five legendary planets
status: done
owner: scribe
scope: rules
created: 2026-12-14
---

## Goal

The rules state that the PAX content set adds the 24 Discordant Stars / Uncharted Space map tiles (16 blue, 8 red)
with their planets to every PAX map source (Milty slices, random map, map strings), that the DS faction homes are
not part of it, and how the five new legendary planets work in this engine.

## Context

- User decisions 2026-12-14: Milty also uses the Discordant Stars tiles; only the map tiles, never the DS factions
  (the `d01-d34` homes); all of it is PAX only (official game unchanged); their legendaries get coded; tier of `d105`
  (Inan / Swog, no tier in TI4 Lab) = low.
- Tiles (fact, assets): `assets/systems/d100.json`..`d123.json`, `"source": "uncharted_space"`, 16 blue + 8 red, TI4
  Lab ids `4253-4276` as aliases (e.g. `d105.json:9` alias `4265`). Wormholes / anomalies: `d104` nebula, `d109`
  alpha, `d119` beta + nebula, `d120` nebula + asteroid field, `d121` asteroid field + gravity rift, `d122` gamma +
  gravity rift, `d123` alpha + beta + supernova; `d117`, `d118` empty red. DS faction homes `d01-d34` (`source: ds`)
  and `d35a`, `d35b`, `d36` are excluded.
- Milty tiers for these tiles (TI4 Lab `miltyTileTiers.ts`, by alias): high `d110 d111 d112 d113 d114 d116`; medium
  `d100 d101 d102 d103 d106 d107 d108 d109 d115`; low `d105` (user decision); red `d104 d117 d118 d119 d120 d121 d122
  d123`.
- Legendary texts (assets, verbatim source): `assets/planets/silence.json:26-27` (Imperial Salvage Yard),
  `echo.json:27-28` (Bi-Phasic Generators), `tarrock.json:28-29` (Council Black Site), `prism.json:27-28` (Mystic
  Library), `domna.json:28-29` (Fractal Gate). No ruling exists for them in `docs/rules_tirules/` (grep - none).
- User decisions 2026-12-14 for the open points:
  - Prism: the gained technology is any technology you do not own that is not a faction technology and not a unit
    upgrade, any colour, with the same number of prerequisite symbols as the purged one; its prerequisites need not be
    met (the card replaces the normal way of gaining it).
  - Tarrock: an offer right after the agenda is revealed; the prediction (For / Against or a candidate) is public in
    the Activity feed ("aloud"); when the outcome resolves and matches, draw 1 secret objective; if the agenda is
    discarded with no outcome, nothing is drawn (the card stays exhausted).
  - Domna: only the one ship moves (units it transports stay); "adjacent" is normal adjacency incl. wormholes (R2);
    the destination has no other player's ships.
  - Echo: any system on the board without planets and without a frontier token, not necessarily near the player.
  - Silence: placement (not production): normal reinforcement limits; any system with 1+ of your ships.
- Sections: legendary planets `docs/rules/R60.md:1-25` (60.1-60.6, implemented list `:9-23`); PAX content set
  `docs/rules/R67.md`; Milty tiles `docs/rules/R44.md` 44.5d (T-0530).

## Steps

1. `docs/rules/R67.md` - new subsection "Discordant Stars map tiles" (sources: user decisions 2026-12-14 + assets):
   the 24 tiles and their planets are part of PAX; DS factions, `d01-d36` excluded; used by Milty, random map and map
   strings in a PAX game; the official game never loads them.
2. `docs/rules/R60.md` - one entry per legendary (Silence, Echo, Tarrock, Prism, Domna): card text, timing, the user
   decisions above, "PAX only (R67)".
3. `docs/rules/R44.md` 44.5d - one line: in a PAX lobby the tile pool includes the DS tiles with the tiers above.

## Done when

- R67, R60 and R44 carry the text above with the source line; no `⚠️ ASSUMPTION` left for these five planets.
- `tests/test_tickets.py` green.

## QA

```bash
uv run pytest -q tests/test_tickets.py
uv run python -m src.audit
```

## Out of scope

- Code, assets, lore (T-0550..T-0555). DS factions, DS homes, other DS content.

## Result

Done (rules only, no code/assets touched):

- `docs/rules/R67.md` 67.15 "Discordant Stars map tiles": the 24 tiles `d100`-`d123` (16 blue, 8 red,
  `"source": "uncharted_space"`, TI4 Lab aliases 4253-4276) and their planets are part of PAX and used by
  Milty slices, the random map and map strings; DS factions and homes `d01`-`d36` excluded; official game
  never loads them. Anomalies/wormholes listed from the assets (verified by script: counts, `tileBack`,
  `isNebula`/`isAsteroidField`/`isGravityRift`/`isSupernova`, empty `d117`/`d118`).
- `docs/rules/R60.md` 60.7: one entry per legendary (Silence, Echo, Tarrock, Prism, Domna) with the ability
  text quoted verbatim from `assets/planets/<id>.json` (checked programmatically, including the
  `legendaryNotes` of Echo and Domna), timing, the user decisions of 2026-12-14, and "PAX only (R67)".
  No `⚠️ ASSUMPTION` for these five planets.
- `docs/rules/R44.md` 44.5d: one bullet — in a PAX lobby the Milty tile pool includes the DS tiles with the
  TI4 Lab tiers (high/medium listed, red listed) and `d105` = low by user decision.
- This ticket: `status: review` + this section.

QA: `uv run pytest -q tests/test_tickets.py` — 6 passed. `uv run python -m src.audit` — OK (same warnings
as before / clean). Full suite not run, per instructions (another session uses the CPU).
