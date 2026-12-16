---
id: T-0656
title: Docs for PAX 1.1 - plan chapter, decisions D9-D11, card texts side by side (Black Spectrum 1.0 and 1.1)
status: open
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
