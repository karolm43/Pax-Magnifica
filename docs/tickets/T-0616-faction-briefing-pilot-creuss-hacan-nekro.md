---
id: T-0616
title: Faction briefing pilot - Creuss, Hacan, Nekro for the user's review
status: done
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

## Result

Added the three pilot briefings (`docs/briefing/ghost.md`, `hacan.md`, `nekro.md`); the real-folder guard in
`tests/test_faction_briefing.py` parses and resolves them (12 passed). Each Rules to remember bullet was checked
against the exact text of its tagged ruling.

Rule bullets and tags for user review:

- **ghost**: Slipstream ignores the Creuss Gate, Hil Colish and gamma wormholes `[F_creuss#Slipstream]`; Creuss
  Gate gets a frontier token `[F_creuss#Creuss Gate]`; Creuss home system is on the board edge
  `[F_creuss#Creuss Gate]`; IFF pre-exchange deals are non-binding `[F_creuss#Creuss IFF (Promissory Note)]`; IFF
  works without Wormhole Generator `[F_creuss#Creuss IFF (Promissory Note)]`; Enforced Travel Ban ignores Creuss
  `[F_creuss#Quantum Entanglement]`; Dimensional Splicer target chosen by Creuss
  `[F_creuss#Dimensional Splicer (Technology)]`; Sai Seravus needs movement through a wormhole
  `[F_creuss#Sai Seravus (Commander)]`.
- **hacan**: Guild Ships does not create neighbor status `[F_hacan#Guild Ships]`; one transaction per player per
  turn `[F_hacan#Guild Ships]`; any number of action cards may be traded `[F_hacan#Arbiters]`; Trade Convoys
  returns on system activation `[F_hacan#Trade Convoys (Promissory Note)]`; QDN needs 3 trade goods before the
  token `[F_hacan#Quantum Datahub Node (Technology)]`; Wrath of Kenara once per die
  `[F_hacan#Wrath of Kenara (Flagship)]`; Wrath of Kenara only on combat rolls
  `[F_hacan#Wrath of Kenara (Flagship)]`; Gila cannot add votes after casting zero
  `[F_hacan#Gila the Silvertongue (Commander)]`.
- **nekro**: Galactic Threat needs a prediction `[F_nekro#Galactic Threat]`; speaker tie-break / no-votes
  technology ineligible `[F_nekro#Galactic Threat]`; Technological Singularity only during combat, not Space
  Cannon/bombardment `[F_nekro#Technological Singularity]`; removed-not-destroyed does not trigger
  `[F_nekro#Technological Singularity]`; Technology secondary gives command tokens for a strategy token and four
  resources `[F_nekro#Propagation]`; "when" research triggers work, "after" never do `[F_nekro#Propagation]`;
  Valefar cannot copy a mech `[F_nekro#Valefar Assimilator (Technology)]`; Antivirus timing and participation
  `[F_nekro#Antivirus (Promissory Note)]`.

STOP for user approval of format and tone before T-0619 / T-0620.

### Attempt 2

2026-12-16: the user rejected the v1 ghost/hacan/nekro briefings (the strategy advice was wrong and the rule picks
were trivia). The user writes all briefings himself.

- Deleted the three v1 pilot files (`docs/briefing/ghost.md`, `hacan.md`, `nekro.md` as written in Attempt 1).
- Added `docs/briefing/drafts/README.md` and one skeleton per official faction (30 files, 17 base + 7 PoK +
  `keleres.md` for the three Keleres variants + 5 Thunder's Edge; no DS/PAX/homebrew). Each draft has TODO
  placeholders and verbatim `CANDIDATES` blocks for every faction component and every ruling bullet of its
  `F_*.md` file, each with its source tag.
- Added 30 top-level lorem placeholder briefings in `docs/briefing/` so the briefing window (T-0617/T-0618) can
  be built now; the user overwrites them from his drafts. `docs/briefing/drafts/` is a subfolder, never scanned
  by the real-folder guard.
- Guard: `uv run pytest -q tests/test_faction_briefing.py tests/test_tickets.py` green.

No compiled code or test changes.

2026-12-16: Obsidian (flip side of the Firmament) gets its own draft and placeholder; its candidates use all `x` Obsidian headings in F_firmament.md, and neutral stays excluded as not a player faction.

Reviewer APPROVE on attempt 2 (12 factions sampled for verbatim components, all 30 drafts checked for rulings). Follow-ups for the director: drafts README should name the neutral/obsidian exclusions; no briefing fallback for obsidian after the Firmament flip (button hides).
