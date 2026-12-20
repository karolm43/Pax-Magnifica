---
id: T-0824
title: Rulings check of the four reaction cards whose coded timing differs from their card text
status: done
owner: rulings
scope: rules
created: 2026-12-20
---

## Goal

For each of four reaction cards, establish from the rules authority when the card may be played, so the game opens
its play window at exactly that moment: either the coded timing is right (and we record why), or it is wrong (and a
fix ticket follows).

## Context

- Spec: `docs/plans/architecture-deepening.md` § "Phase 09". Programme invariant: rules are settled before code.
- Authority: `docs/rules_tirules/C_action_cards.md` (official), `docs/rules_pax/` (PAX); card text in
  `assets/data/action_cards/` (official and PAX entries, `window` field). Our summary: `docs/rules/R54.md` (action
  cards / reaction windows). Never read `docs/RULES.md` or `docs/rules_tirules/tirules.json` in full.
- Coded points come from `declare_reaction(..., points=...)`; the text-derived points come from
  `classify_window(card.window)` (`src/core/game_events.py:734-779`, regex heuristics), used by `spec_for`
  (`src/core/reaction_cards.py:239-258`).
- The four differences (explore 2026-12-20):
  1. Official `emergency` (Emergency Repairs) - `src/core/hooks/reactions_combat.py:558-566` declares
     `(COMBAT_ROUND, START)`, `(COMBAT_ROUND, END)`, `(COMBAT_STEP, START)`; text "At the start or end of a combat
     round" derives only `(COMBAT_ROUND, START)`.
  2. PAX `salvage` - `src/core/hooks/reactions_combat.py:1738-1741` declares `(HITS_ASSIGNED, BEFORE)`; text "At the
     start of the "Assign Hits" step of a space combat" derives `(HITS_ASSIGNED, START)`.
  3. PAX `bribery` - `src/core/hooks/reactions_agenda.py:1195-1201` declares `(AGENDA_OUTCOME_RESOLVED, DURING)`;
     text "After the votes cast on an agenda are tallied" derives nothing (unclassified).
  4. PAX `confusing` (Confusing Legal Text) - `src/core/hooks/reactions_agenda.py:1274-1280` declares
     `(AGENDA_OUTCOME_RESOLVED, DURING)`; derived `(AGENDA_OUTCOME_RESOLVED, WHEN)`.
- Only official content decides the release gate; PAX verdicts are still recorded.

## Steps

1. For each card: quote the asset text, the authority ruling(s) (file + section/bullet id), and say what the window
   is in game terms (which step, before/after which other effects).
2. Verdict per card: **code right** (the parser is too coarse; give the one-line `reason` and the `ruling` id to put
   at the call site in T-0825) or **code wrong** (describe the correct window; the director writes a fix ticket).
   A case with no source is `⚠️ ASSUMPTION` and goes to the user, not decided here.
3. If `docs/rules/R54.md` disagrees with the authority on any of these, fix `R54.md` in this ticket.
4. `+docs/audit/2026-12-20/TIMING_OVERRIDES.md` - the four verdicts in a table: card, content set, asset text,
   ruling id, coded points, correct points, verdict, reason.

## Done when

- `docs/audit/2026-12-20/TIMING_OVERRIDES.md` has a sourced verdict for all four cards (no verdict without a
  ruling or asset citation).
- Any `R54.md` correction is made; `uv run pytest -q tests/test_ruling_coverage.py tests/test_rules_links.py` green.

## QA

```bash
uv run python -m tests.rulings C_action_cards
uv run pytest -q tests/test_ruling_coverage.py tests/test_rules_links.py
```

## Out of scope

- Any change under `src/` (T-0825 records the reasons; code fixes get their own tickets).
- Other overrides that already equal the text-derived points.

## Result

Verdicts, paste-ready `ruling=`/`reason=` values and citations: `docs/audit/2026-12-20/TIMING_OVERRIDES.md`.
All four overrides are **code right** (Emergency Repairs official; Salvage, Bribery, Confusing Legal Text PAX).
`docs/rules/R54.md` is unchanged: it has statements only for Emergency Repairs (54.10) and Confusing Legal
Text (54.5) and is silent on Salvage and Bribery; no contradiction. No `?? ASSUMPTION`, no conflicts, no file
under `src/`, `tests/`, `frontend/` or `QUEUE.md` touched. Not committed.

### QA

```bash
uv run python -m tests.rulings C_action_cards
uv run pytest -q tests/test_ruling_coverage.py tests/test_rules_links.py
```

- `tests.rulings C_action_cards`: exit 0 (contract printed).
- `pytest`: 17 passed.

### Attempt 2

Rework after Ponytail Review (Code Review approved; docs only: audit file and this ticket).

1. One paste-ready `ruling=` value per card in the audit table: PAX ids marked `pax:`
   (`pax:C_action_cards/salvage/1`, `pax:C_action_cards/bribery/3`,
   `pax:C_action_cards/confusing-legal-text/2`); Emergency Repairs lists all three official ids joined
   with `", "` (`C_action_cards/emergency-repairs/1, C_action_cards/emergency-repairs/2,
   C_action_cards/emergency-repairs/3`). Added a note that official `C_action_cards/bribery/3` is a
   different ruling (spend zero trade goods) and that official `C_action_cards/confusing-legal-text/2`
   differs from the PAX `/2`, so the guard must dispatch on corpus.
2. Added an explicit one-line `reason=` per card (under ~120 chars) keeping the load-bearing clause
   (Bribery: PAX preamble / before outcome-changing effects; Confusing: before Drive the Debate /
   resolution); the long explanations moved to a Justification section.
3. Test-evidence flow paths corrected to `tests/factions/test_flows_absol.py`.
4. Removed the pasted `tests.rulings` output dump and the duplicated verdict table from this ticket;
   it now points to the audit file. Test evidence trimmed to the timing tests (Emergency /1-/3,
   Salvage /1, Bribery /3 `tests/test_pax_action_cards.py:1930`, Confusing /2 `:2081`, lines verified).
5. Confusing Legal Text wording fixed: `agenda_phase.py:1253-1254` discards the shown card (Covert
   Legislation); it does not reveal a hidden agenda.
6. R54 note now says R54 has statements only for Emergency Repairs and Confusing Legal Text and is
   silent on Salvage and Bribery.

QA re-run:
- `uv run pytest -q tests/test_ruling_coverage.py tests/test_rules_links.py` -> 17 passed.
