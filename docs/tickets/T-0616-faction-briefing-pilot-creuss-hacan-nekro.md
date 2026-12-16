---
id: T-0616
title: Faction briefing pilot - Creuss, Hacan, Nekro for the user's review
status: open
owner: scribe
scope: docs
created: 2026-12-15
---

## Goal

Three finished faction briefings that the user reads and approves before the other 27 are written: one complex
movement faction (Ghosts of Creuss), one economy faction (Emirates of Hacan) and one unusual-engine faction (Nekro
Virus). Each tells a new player how the faction plays, what makes it different, which rules and edge cases to keep
in mind, and the usual traps.

## Context

- Format and rules: `docs/briefing/README.md` (T-0615). Tags must resolve (guard `tests/test_faction_briefing.py`).
- Sources, in this order of authority (AGENTS.md "Rules discipline"): `docs/rules_tirules/F_creuss.md`,
  `F_hacan.md`, `F_nekro.md` (+ generic `C_*.md` / `R_*.md` when a point is generic); component texts and numbers in
  `assets/data/factions/base.json` (`ghost`, `hacan`, `nekro`), `assets/data/abilities/`, `assets/data/technologies/`,
  `assets/data/leaders/`, `assets/data/units/`, `assets/data/promissory_notes/`, `assets/data/breakthroughs/` (grep the id; read only the entries).
  Our summaries `docs/rules/R<NN>.md` only to cross-check. Never write a rule or a number from memory.
- Pick "Rules to remember" points that change how a player acts or that new players get wrong (e.g. Creuss:
  `Slipstream` does not apply to the Creuss Gate; the home system is off the board; Creuss IFF deals before the
  exchange are non-binding). Skip trivia.
- "How you play" / "Your edge" / "Watch out" are advice in plain words; they may not state a rule that is not in the
  sources. No strategy claims about other factions' cards that are not in the sources.
- File ids: `docs/briefing/ghost.md`, `docs/briefing/hacan.md`, `docs/briefing/nekro.md` (frontmatter `faction`
  = the asset `alias`).
- English, plain sentences, no em-dash chains, no marketing tone (`humanizer` skill if needed).

## Steps

1. `+docs/briefing/ghost.md`
2. `+docs/briefing/hacan.md`
3. `+docs/briefing/nekro.md`
4. Run the guard; then the `rulings` agent reads each "Rules to remember" bullet against its tag and reports any
   bullet that says more than the ruling - fix those before `review`.

## Done when

- Three files pass the guard; every rule bullet is confirmed by `rulings`; `## Result` lists for each faction the
  rule bullets and their tags so the user can review quickly.
- The orchestrator stops here and asks the user to approve the format and tone (T-0619 / T-0620 are blocked on it).

## QA

```bash
uv run pytest -q tests -k test_faction_briefing
```

## Out of scope

- Code, other factions, DS factions, `factionLore.ts`.
