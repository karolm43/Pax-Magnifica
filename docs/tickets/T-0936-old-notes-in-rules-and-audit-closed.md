---
id: T-0936
title: Rules and audit files no longer list gaps that were closed long ago
status: open
owner: scribe
scope: docs
created: 2026-12-25
---

## Goal

Whoever looks for open work in `docs/rules/` and `docs/audit/` finds only open work. Today several "not enforced", "TODO" and "21 open findings" notes describe things the game has been doing for weeks.

## Context

Found by the director's review of the backlog on 2026-12-25. Read the code before changing a note; when the code does not do it, leave the note and put it into `## Result`.

| Note | Why it looks old |
|---|---|
| `docs/rules/R38.md` 38.4 "Capacity after losses ... not currently enforced" | `src/core/space_cannon.py:1354` `_capacity_now` |
| `docs/rules/R46.md` 46.3 "SIMPLIFICATION / GAP": no mech or infantry in reinforcements | mech from the board: `src/core/exploration.py:746`; infantry is never limited (`production.reinforcements_left` gives `None`) |
| `docs/rules/R53.md` `infiltrate`: "remove from board unimplemented" | `src/core/hooks/reactions_tactical.py:917-957` |
| `docs/rules/R43.md` 43.3 "TODO: the agenda phase does not yet have a separate core module" | `src/core/agenda_phase.py` |
| `docs/rules/R30.md` 30.9 "The 7-card hand limit is not modeled", "`/state` exposes deck contents" | `src/core/hand_limit.py`; `visibility.project_strict` |
| `docs/rules/R40.md` 40.3 TODO: Custodians token, Plasma Scoring, Magen Defense Grid, X-89, Harrow | check each one by itself |
| `docs/rules/R39.md` end of 39.3, TODO: no window after production and after Commit Ground Forces | `src/core/limits.py` `enforce_limits`; check both moments |
| `docs/rules/R44.md` 44.2, 44.2a, 44.4 to 44.6: assumptions about tokens, observers, absent players | seat tokens, `project_strict`, spectators (44.5b), covered seats (`docs/rules/R65.md` 65.10) |
| `docs/audit/gate_manual.json` `playtest_agent.open_findings: 21` | PT-01 to PT-21 were given to tickets T-0484 to T-0502, all done |
| `docs/plans/card-text-notes.md` "awaiting the user's per-card decision" | T-0089 removed all notes; no `[Note` is left in `frontend/src/entities/data` |

An assumption of a design kind (how the app works, not a rule of the game) that the user has used for weeks is still the user's to confirm: keep the mark, only correct what is factually old.

## Steps

1. Check every row in the code, then correct the note in place: what the game does, with the file that does it. No new rules and no new numbers.
2. `docs/audit/gate_manual.json`: for each PT number find the ticket and its `## Result`; set the count to the findings that are really open.
3. `docs/plans/card-text-notes.md`: status "closed by T-0089" at the top; the tables stay as history.
4. The placeholder names of Nekro (`???_ERROR_ERROR_???`, `???_NULL_REFERENCE_???` in `assets/data/technologies/pok.json`, `tfTitle` in `assets/data/leaders/pok.json`, `frontend/src/entities/data/leaders.ts:240`): find out whether any screen can show them and write
   the answer into `## Result`. Change no data.
5. `docs/ANIMATIONS_LORE.md`: the counts in the header. `docs/rules/R64.md` 64.4: a row for every hero with a board effect that has none, taken from the code of the layers.

## Done when

- Every row of the table is corrected or listed in `## Result` with the reason why it stays.
- `## Result` lists the `⚠️ ASSUMPTION` marks about rules of the game that are left in `docs/rules/`, one line each, for the user.
- The guards of rules and rulings are green.

## QA

```bash
uv run pytest -q tests/test_tickets.py tests/test_gate.py tests/test_ruling_coverage.py
```

## Out of scope

- Code, card data, `docs/rules_tirules/`, `docs/rules/R47.md` 47.9 (closed by the user on 2026-12-25), `docs/audit/GATE.md` (generated).
