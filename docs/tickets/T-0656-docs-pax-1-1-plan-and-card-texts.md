---
id: T-0656
title: Docs for PAX 1.1 - plan chapter, decisions D9-D11, card texts side by side (Black Spectrum 1.0 and 1.1)
status: done
owner: scribe
scope: docs
created: 2026-12-16
---

## Goal

The PAX planning documents describe PAX 1.1: the user can open `docs/plans/pax-karty.md` and, for every card the
Black Spectrum Beta 0.1 update changed, read the official text, the Black Spectrum text we had in PAX 1.0 and the
new Black Spectrum text of PAX 1.1 one under another; the plan has a PAX 1.1 chapter with the full change table.

## Context

- User requests 2026-12-16: "write it into the PAX documents (pax dodatek plan etc.), take the new things too";
  "keep the version before the update: Black Spectrum 1.0 and 1.1".
- Decisions to record (dated 2026-12-16): U1-U6 and P1-P24 exactly as written in
  `docs/tickets/T-0648-rules-pax-1-1-black-spectrum-beta.md`; queue placement: PAX 1.1 runs before the whole-game
  tests (QUEUE step 9a).
- Old texts (PAX 1.0) = `assets/data/**/black_spectrum.json` at commit `50f20a0d`
  (`git show 50f20a0d:assets/data/<category>/black_spectrum.json`); new texts (PAX 1.1) = the same files after
  T-0647, T-0649..T-0655; official texts = the official entry named by `homebrewReplacesID`.
- `docs/plans/pax-karty.md` format: per card `#### <name>`, then `**Official**` / `**Black Spectrum**` quote blocks
  and a `**Wybór:**` line; the TOC lives in `docs/plans/pax-dodatek-plan.md` between `<!-- spis-kart -->` markers.
  Polish prose stays Polish in these two files (they are the user's planning documents); card texts stay English.
- Plan file: `docs/plans/pax-dodatek-plan.md` (D-table at the "## 2. Decyzje ogólne" section, "### Zakres" counts,
  chapter list ends with "## 13. Co zrobić teraz").
- Also scan `rg -n "PAX 1\.0" docs --glob "!docs/archive/**" --glob "!docs/tickets/**" --glob "!docs/audit/**"`
  and update lines that mean the CURRENT version (e.g. `docs/WARIANTY.md`, `docs/README.md`); generated reports are
  regenerated, never hand-edited (`docs/PAX_COVERAGE.md` via `uv run python -m src.audit.pax_coverage --write`).

## Steps

1. `docs/plans/pax-dodatek-plan.md`:
   - D9 row: "PAX 1.0 -> 1.1 (rozdz. 14)"; add D10 (Black Spectrum Beta 0.1 taken whole, without agendas and relics,
     plus new cards) and D11 (PAX 1.0 saves rejected) - both 2026-12-16.
   - "### Zakres" counts: public 27 -> 31, secret 18 -> 21, technologies 46 -> 47, action cards 9 -> 11 unique.
   - New "## 14. PAX 1.1 - Black Spectrum Beta 0.1 (2026-12-16)": the table `karta | BS 1.0 | BS 1.1 | co się zmienia
     | ticket` for every changed card (numbers, new conditions, new mechanics, wording, new cards), U1-U6, accepted
     P1-P24, the out-of-scope list (agendas, relics, Discordant Stars, monuments, BSP Political Secret), and the
     note that the new Beta texts may still change (the author calls Intimidate Council 3 and Lead from the Front 5
     "a test").
   - TOC between `<!-- spis-kart -->` markers: add the 10 new cards.
2. `docs/plans/pax-karty.md`: for each changed card the version block becomes `**Official**`, `**Black Spectrum 1.0**`
   (old text, from `50f20a0d`), `**Black Spectrum 1.1**` (new text); `**Wybór:**` B 1.1. New cards (Lucky Shot,
   Ancient Burial Sites, Light/Wave Deflector, Build Defenses, Construct Massive Cities, Improve Infrastructure,
   Protect the Border, Produce en Masse, Destroy Heretical Works, Form a Spy Network) get `**Official**` and
   `**Black Spectrum 1.1**` with "(nowe w 1.1)"; place them in the matching chapter (4, 5, 7). Update the chapter
   count table at the top.
3. Other docs found by the scan in Context - current-version lines say PAX 1.1.
4. `docs/PROGRESS.md` - one short section for the PAX 1.1 block (after the code tickets are done).

## Done when

- Every card changed by Beta 0.1 shows Official / Black Spectrum 1.0 / Black Spectrum 1.1 in `pax-karty.md`;
  the 10 new cards show Official / Black Spectrum 1.1.
- `pax-dodatek-plan.md` has D10, D11, the updated D9 and chapter 14; Obsidian links (`[[pax-karty#...]]`) resolve
  to existing headings.
- No current-version line in the scanned docs still says PAX 1.0.

## QA

```bash
uv run pytest -q tests/test_tickets.py
uv run python -m src.audit.pax_coverage --write
```

## Out of scope

- Code, `assets/`, `docs/rules/` and `docs/rules_pax/` (T-0646..T-0655, T-0648).
- Archived docs and old tickets.

## Result

### Part 1 (steps 1-2)

Status: in-progress. Steps 3-4 (scan and update other current-version "PAX 1.0" docs, `docs/PROGRESS.md`) stay
for later.

- `docs/plans/pax-dodatek-plan.md`:
  - D9 row: `PAX 1.0 -> 1.1 (rozdz. 14)`; added D10 (Black Spectrum Beta 0.1 taken whole without agendas and
    relics, plus new cards) and D11 (PAX 1.0 saves rejected), both dated 2026-12-16.
  - `### Zakres`: public 27 -> 31, secret 18 -> 21, technologies 46 -> 47, action cards 9 -> 11 (14 deck cards),
    promissory notes 25 -> 15 (the 10 Alliance reminder texts are not cards, R67 67.2), total stays 224 (10 new
    cards offset the 10 reminders), 217 replace an official card, 7 new Absol agendas; P3/P4 headings 52/47; the
    scale table and "95 z 224" recomputed for 1.1.
  - New `## 14. PAX 1.1 - Black Spectrum Beta 0.1 (2026-12-16)`: change table (47 rows: 37 changed cards + 10
    new cards) `karta | BS 1.0 | BS 1.1 | co się zmienia | ticket`, U1-U6, P1-P24 (P13 as changed by the user,
    P1 note about one copy in the deck), the 2026-12-16 Raise a Fleet decision, the out-of-scope list (agendas,
    relics, Discordant Stars, 4 monuments, BSP Political Secret, Special Session), the "a test" note for
    Intimidate Council 3 and Lead from the Front 5, and QUEUE step 9a.
  - TOC between `<!-- spis-kart -->` markers: added the 10 new cards; renamed the Super-Dreadnought II link.
- `docs/plans/pax-karty.md`:
  - 37 changed cards now show `**Official**` / `**Black Spectrum 1.0**` (text from `50f20a0d`) /
    `**Black Spectrum 1.1**` and `**Wybór:** B 1.1`. Tech entries keep the `(requirements: ...)` suffix.
  - 10 new cards (Lucky Shot, Ancient Burial Sites, Light/Wave Deflector, Build Defenses, Construct Massive
    Cities, Improve Infrastructure, Protect the Border, Produce en Masse, Destroy Heretical Works, Form a Spy
    Network) show `**Official**` and `**Black Spectrum 1.1 (nowe w 1.1)**`, placed in chapters 4, 5 and 7.
  - Chapter count table at the top: 45 -> 52, 46 -> 47, 37 -> 39; one intro line explains the 1.0/1.1 blocks.
  - `Super Dreadnought II (l1z1x)` heading renamed to `Super-Dreadnought II (l1z1x)` (T-0647 name change).

### QA

- `uv run pytest -q tests/test_tickets.py` -> 6 passed; with `tests/test_docs_numbering.py
  tests/test_rules_links.py tests/test_rules_links_props.py` -> 20 passed.
- Obsidian links: all 353 `[[pax-karty#...]]` links in `pax-dodatek-plan.md` (267 unique targets) resolve to
  headings in `pax-karty.md`; 0 broken.
- `uv run python -m src.audit.pax_coverage --write` skipped: Steps 3-4 are not part of this pass and no card
  data changed here.

### Part 1 - Attempt 2

Reviewer CHANGES_REQUESTED fixes (status stays in-progress; Steps 3-4 still deferred):

- Counts aligned with `docs/rules/R67.md` §67.2 (authority counts unique cards; Alliance reminder texts are not
  cards): `docs/plans/pax-dodatek-plan.md` Notki 25 -> 15 with a separate note about the 10 Alliance reminders,
  total 234 -> 224, `Z 234 pozycji 227 podmienia...` -> `Z 224 pozycji 217 podmienia...`.
- Scale table recomputed for 1.1 on the 166 Black Spectrum cards of chapters 4-7 (excluding the 10 Alliance
  reminders) by comparing official and BS 1.1 texts; method stated in one line under the table: numbers-only
  12, official text nearly all kept + condition/effect 69, part changed 37, mostly new 48, no official
  counterpart 0 (Absol rows unchanged). `86 z 234` -> `95 z 224` (12 + 69 + 0 + 14). Ticket Result corrected
  from the stale 234/227/86 claims.
- P13 in chapter 14: removed delta/epsilon from the choosable-type parenthetical; only present alpha/beta/gamma
  types are offered, at least 1 type required (delta and epsilon are never offered). Emissary Taivra table row
  aligned.
- QA re-run: `uv run pytest -q tests/test_tickets.py tests/test_docs_numbering.py tests/test_rules_links.py`
  -> 17 passed. Obsidian links still resolve: 353 links (267 unique targets), 0 broken.

### Part 2 (steps 3-4)

status: done. Steps 3-4 done: current-version "PAX 1.0" lines updated to PAX 1.1 and the PAX 1.1 block section
appended to `docs/PROGRESS.md`. Docs only; no code, no hand-edited generated report.

#### Step 3 - scan and updates

Scan: `rg -ni "pax[ -]1\.0" docs --glob "!docs/archive/**" --glob "!docs/tickets/**" --glob "!docs/audit/**"`
(case-insensitive, so the `pax-1.0` content-set id is caught too).

Updated (lines that mean the current version):

- `docs/WARIANTY.md`: title "Game Content Sets: Official and PAX 1.1"; content set id `pax-1.0` -> `pax-1.1`;
  the manifest example shows `"version": "1.1"`.
- `docs/RULES.md` row 67: link text follows the current R67 heading (`PAX 1.1 - content set, composition and card
  choices (2026-12-16)`). The trailing count `191` is left untouched: it predates T-0648 (R67 has 783 lines now)
  and no row keeps that column current.
- `docs/plans/bot-ti4-plan.md`: the frozen PAX set the bot plan starts from and trains on at stage 9 is PAX 1.1.
- `docs/plans/pax-balans-plan.md`: the balance work runs after PAX 1.1; the versioning rule reads "PAX 1.1 stays
  frozen, fixes go to 1.2, 1.3 etc."; stage B6 releases PAX 1.2.
- `docs/plans/pax-dodatek-plan.md`: P9 heading "Test całości i zamrożenie PAX 1.1" (the freeze target is now the
  1.1 set). D9, D11 and the `pax-1.0` mentions in chapter 14 are history and stay.

`docs/README.md` has no "PAX 1.0" line (the ticket's other example) - nothing to change there.

Left on purpose, with the reason:

- Generated reports, never hand-edited: `docs/PAX_COVERAGE.md` and `docs/PAX_LORE_AUDIT.md` - their "PAX 1.0"
  title is printed by `src/audit/pax_coverage.py` and `scripts/gen_lore_template.py`. The QA regeneration produced
  no diff.
- Parked trailer workstream: `docs/trailer/RULES.md`, `docs/trailer/SCENARIUSZ.md` (ACT 5 name, card T6, shot 42,
  montage heading, T6 line) and `docs/handoff/TRAILER.md` (dated 2026-12-09). The script is frozen with 2026-12-09
  counts and recorded takes; for when the trailer resumes: `frontend/trailer/cinema.trailer.ts` still selects
  `[aria-label="PAX 1.0 expansion"]` while the UI label is "PAX 1.1" (from `PAX_CONTENT_SET`), and
  `frontend/trailer/timeline.mjs` still prints "PAX 1.0".
- `docs/plans/pax-foundation-audit.md:468`: quotes the old R67.8 point 7 inside a dated audit (T-0092 "in
  flight"); historical record.
- `docs/rules/` and `docs/rules_pax/` are out of scope (T-0646..T-0655, T-0648). Their "PAX 1.0 rulings dropped"
  lines are history; the headings ("# PAX 1.0 Relics" and others) are stripped by the rules browser marker test
  `tests/test_rules_content.py`, which accepts any PAX version.
- `docs/PROGRESS.md` lines 415 and 417: the T-0648 and T-0646 entries of block 90, history.

#### Step 4 - PROGRESS

Appended `## PAX 1.1 block finished (2026-12-17, QUEUE step 9a): Black Spectrum Beta 0.1 cards in play
(T-0652..T-0656)` at the end of `docs/PROGRESS.md`: player-facing changes of T-0652..T-0655 with commit hashes,
the T-0656 docs work, open items (backend restart before manual play; Scramble Frequency vs Lucky Shot - no ruling
in the rules docs yet, the user decision of 2026-12-17 is recorded in the open T-0685 together with the T-Ro and
Intimidate Council todo rulings; PAX lore 248 of 275 entries have no PAX-specific lore text, 38 of them "mostly
new"), the deliberately untouched scan hits, and the next queue steps.

#### QA

- `uv run pytest -q tests/test_tickets.py` -> 6 passed.
- `uv run pytest -q tests/test_docs_numbering.py tests/test_rules_links.py tests/test_rules_links_props.py` -> 14
  passed.
- `uv run python -m src.audit.pax_coverage --write` -> wrote `docs/PAX_COVERAGE.md`, no git diff (already current
  after T-0655's regeneration).
- Re-scan after the edits: only the intended hits above remain (generated reports, trailer workstream, dated audit,
  D9/D11/ch. 14/PROGRESS history, `docs/rules`, `docs/rules_pax`).
- No Obsidian link targets the renamed P9 heading (`rg "P9\." docs` finds only the heading).
- Skipped: backend and frontend test suites and ruff/mypy (no code touched).
