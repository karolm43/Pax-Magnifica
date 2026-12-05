---
id: T-0074
title: Write the PAX rules section R67 from the decided plan
status: done
owner: scribe
scope: rules
created: 2026-12-05
---

## Goal

Every later PAX ticket needs a written rules source. This ticket turns the decided PAX plan into
`docs/rules/R67.md`, so builders cite R67 instead of the Polish planning notes. No code changes.

## Context

- Plans (Polish, decided by the user): `docs/plans/pax-dodatek-plan.md` (chapters 1, 2, 9, 11),
  `docs/plans/pax-karty.md` (the `**Wybór:**` line per card), `docs/plans/pax-balans-plan.md` §4.
- Decisions of 2026-12-05 are in `pax-dodatek-plan.md` under "Potwierdzone".
- Format model: an existing section, e.g. `docs/rules/R66.md`; the index table in `docs/RULES.md`
  (read only the table of contents, never the whole file).
- Card texts are NOT copied into R67: the source of every card text is `assets/data/**`.

## Steps

1. `docs/rules/R67.md` — English. Sections:
   - 67.1 What PAX is: one content set "PAX 1.0" = official game (base, PoK, Codexes, Thunder's Edge) plus
     the per-card choices. Chosen at game creation, fixed for the whole game; off = official game unchanged.
   - 67.2 Composition by category with the source rule (B for objectives, technologies, leaders, mechs,
     breakthroughs, promissory notes, action cards, exploration, plots; A for agendas and Political Secret).
     Out of scope list (BSP agendas, Absol technologies and mechs, Discordant Stars, BSP monuments,
     Special Session — D6).
   - 67.3 Relic deck: Absol over Black Spectrum over official, plus the 4 Absol-only relics; list every relic
     with its chosen version, exactly as in `pax-karty.md` chapter 3.
   - 67.4 Shard of the Throne: Absol text, default 3 copies, 1-3 set at game creation.
   - 67.5 Decisions D1-D9 with the user's choices; D7 proponent/dissenter interpretation; Overrule confirmed;
     Hyperlane Development Program does not need hyperlanes on the board; victory threshold 10 VP.
   - 67.6 Alliance: in PAX each Alliance note follows its owner's faction version (10 BSP factions),
     official for the rest.
   - 67.7 Open ambiguities, each marked `⚠️ ASSUMPTION` / open: Malevolency `_x0003_` glyph, the six questions
     for the Black Spectrum authors (`pax-balans-plan.md` §4).
   - 67.8 Definition of a finished PAX card (plan chapter 11) and the combinations to test separately.
2. `docs/RULES.md` — add row 67 to the table of contents only, in the same format as rows 60-66.

## Done when

- `docs/rules/R67.md` exists, is English, cites the plan files and `assets/data` as sources.
- Every relic in `pax-karty.md` chapter 3 appears in 67.3 with the same version letter.
- `docs/RULES.md` has the row for 67 and nothing else changed there.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git diff --stat
```

## Out of scope

- Any code, `assets/`, tests, other rules sections, the plan files themselves.
- Inventing rules: anything not in the plans goes into 67.7 as an open question.

## Result

### Changed files

- `docs/rules/R67.md` (new) - PAX 1.0 as a rules section: 67.1 what the set is (one switch, fixed for the
  whole game, PAX off = official game unchanged, old `absol_*`/`bsp_*` saves rejected), 67.2 the composition
  table (224 unique entries + relics, 217 of them replacements, the 7 new Absol agendas, the out-of-scope
  list), 67.3 the relic deck with all 27 relics and the same version letter as `pax-karty.md` chapter 3,
  67.4 Shard of the Throne, 67.5 D1-D9 plus Overrule, Hyperlane Development Program and the 10 VP threshold,
  67.6 Alliance per owning faction, 67.7 four open items, 67.8 the definition of a finished card and the seven
  combinations of plan chapter 11.
- `docs/RULES.md` - one row for section 67 after row 66, nothing else changed.
- `docs/tickets/T-0074-pax-rules-section.md` - status `review` and this result.

The rule of 67.3 was checked relic by relic against `pax-karty.md` chapter 3 (27 relics: 2 B, 18 A, 7 O), and
the composition counts against the `spis kart` lists and plan section 1: 14 + 13 public, 18 secret, 22 + 24
technologies, 11 unit upgrades, 22 leaders, 8 mechs, 3 breakthroughs, 25 notes, 9 + 12 action cards, 3 + 8
exploration, 5 plots, 57 + 60 agendas, 1 Political Secret = 224.

### QA

| command | result |
|---|---|
| `uv run pytest -q tests/test_tickets.py` | 3 passed |
| `uv run pytest -q tests/test_tickets.py tests/test_docs_numbering.py` | 7 passed (section numbers unique, row 67 points at an existing file) |
| `git diff --stat` | one added line in `docs/RULES.md` and nothing else from this ticket; `R67.md` and the ticket are untracked, so they do not appear there |

`docs/ANIMATIONS_PLAN.md`, `docs/plans/pax-dodatek-plan.md`, `docs/plans/pax-karty.md` and
`docs/handoff/ACTIVE.md` were already modified/untracked before this ticket; I did not touch them.

### Skipped

- No code change, so no ruff, mypy or backend pytest beyond the two documentation guards.

### Open questions

- 67.7 keeps four items open: the broken glyph in Malevolency, the missing Black Spectrum rules document, the
  six questions to the authors (balance plan section 4) and several Shard copies on one player. None blocks
  another PAX ticket; each blocks only its own card.
- D7 (proponent/dissenter) is a user decision, not an author answer; author question 4 in 67.7 can still
  change it.
- 67.1 repeats the 2026-12-05 product decisions (single switch, badge, old saves rejected) because later
  tickets need them next to the rules; the UI half belongs to T-0080/T-0081.

Orchestrator 2026-12-05: 67.7 rewritten with the user's answers (Space Dock II, Sarween, objectives, captured infantry, Malevolency, D7, Shard text, speaker breaks ties); 67.4: several Shards per player allowed, exactly one moves per trigger.
