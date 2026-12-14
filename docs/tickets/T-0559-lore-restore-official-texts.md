---
id: T-0559
title: Restore official lore texts that drifted from the assets (cards, planets, five faction lores, Letnev and Hacan current lore)
status: done
owner: scribe
scope: frontend
created: 2026-12-14
---

## Goal

Every lore text that claims to be official reads exactly like the official text in `assets/`: the action cards and
relic whose meaning drifted, the two planets that paraphrase Mirage, the five faction lores with transcription errors,
and Letnev / Hacan show the current official lore instead of the older one.

## Context

- Source: `docs/audit/2026-12-14/LORE_REVIEW.md`, section `## T-0555 verdict` -> "Official and near-official texts".
- User decisions 2026-12-14 (answers 1, 3, 4, 5 to the director):
  1. Meaning-changing near-official entries -> restore the asset text.
  3. Faction lore transcription errors -> fix to the asset text.
  4. Letnev and Hacan -> show the current lore from `assets/data/factions/base.json`.
  5. Obsidian -> keep our text as it is.
- NOT decided yet (do not touch): the ~25 one-word "style pass" swaps (Known/Renowned, flared/glared, planets
  It is/Serves as ...). Also keep ours where the asset has a typo: `insub`, `luthieniv`, `ylir`.
- Files: `frontend/src/entities/lore/cardLore.ts`, `frontend/src/entities/lore/factionLore.ts` (map `FACTION_LORE`;
  `letnev` ~line 253, `hacan` ~630, `nekro` ~1018, `bastion` ~1666, `crimson` ~1742, `deepwrought` ~1806,
  `ralnel` ~1870). Faction lore is either a string or `LoreBlock[]` (`paragraph` / `heading` / `quote`).
- Asset sources:
  - Cards: `assets/data/action_cards/te_actioncards.json` (`crisis`, `puppetsonastring`), the action-card file that
    holds `f_researched`, `rout`, `uprising`, `war_effort` (`grep -rln '"f_researched"' assets/data/action_cards/`),
    `assets/data/relics/absol.json` (`absol_nanoforge` - both sentences of the asset `flavourText`),
    `assets/planets/illusion.json`, `assets/planets/phantasm.json` (each has its own `flavourText`).
  - Factions: `assets/data/factions/base.json` (`nekro`, `letnev`, `hacan`: field `lore`),
    `assets/data/factions/te_factions.json` (`bastion`, `crimson`, `deepwrought`, `ralnel`).
- Verdict word lists to check against (ours / asset): nekro foresight/help, seams/scions, his society/the Mindnet,
  subjugation/elimination, "inherent value of all life"/"intolerant" (meaning reversed) ...; bastion Oridian/Ordinian
  x6, Orlandio/Orlando x4, Cavalry/Chivalry ...; crimson Ixt/Ixth x2, energetic/energistic + one dropped clause;
  deepwrought Tel/Tol x2 ... + one dropped passage, quote not verbatim; ralnel Zio Zeha/Fei Zsha, Zeha/Zsha x2 ...
  The asset is the authority; the list is only a guide.

## Steps

1. `frontend/src/entities/lore/cardLore.ts` - set these entries to the asset `flavourText` verbatim (keep our
   typographic quotes/dashes only if `typography.test.ts` requires them): `actionCard.f_researched`,
   `actionCard.rout`, `actionCard.uprising`, `actionCard.war_effort`, `actionCard.crisis`,
   `actionCard.puppetsonastring`, `relic.absol_nanoforge`, `planet.illusion`, `planet.phantasm`.
2. `frontend/src/entities/lore/factionLore.ts` - `nekro`, `bastion`, `crimson`, `deepwrought`, `ralnel`: make every
   paragraph match the asset `lore` text (words, names, missing clause/passage restored). Our extra `heading` blocks
   may stay; paragraphs are split where the asset has a paragraph break. `deepwrought` quote = asset quote.
3. Same file - `letnev`, `hacan`: replace the lore with the current `base.json` lore (same block style as the other
   factions); quote and quote author stay (they already match the asset).
4. Do not touch ids, comments, other entries, `obsidian`, or the one-word swaps listed in Context.
5. `## Result`: list each changed id with its asset path.

## Done when

- Each listed card entry equals its asset text; the five faction lores and Letnev / Hacan match their asset lore
  paragraph by paragraph (diff is string values only).
- QA green.

## QA

```bash
uv run pytest -q tests/test_gen_lore_template.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/entities/lore src/domains/chronicle src/pages/public/codex
```

## Out of scope

- One-word style swaps on official texts (user has not decided), Obsidian lore, non-official lore, code.

## Result

Done programmatically from the asset JSONs (texts loaded, never retyped); string values only, plus the two
split paragraphs and the two rebuilt Letnev/Hacan lore arrays the ticket calls for. Headings and the closing
quote blocks of the five factions are unchanged (each quote block is the last sentence(s) of the asset's final
paragraph, kept as a quote block as before). Planet/relic flavour is copied without the asset's surrounding
`*...*` italic markers, matching the existing `mirage` / `abyz` / `nanoforge` entries. `typography.test.ts`
tests the `typeset()` conversion itself and requires no characters in the data, so asset characters are kept
verbatim (including the em dash in `crisis`).

Changed ids (`frontend/src/entities/lore/cardLore.ts`):

- `actionCard.f_researched` <- `flavorText` in `assets/data/action_cards/action_cards.json` (alias `f_researched`)
- `actionCard.rout` <- `flavorText` in `assets/data/action_cards/action_cards.json` (alias `rout`)
- `actionCard.uprising` <- `flavorText` in `assets/data/action_cards/action_cards.json` (alias `uprising`)
- `actionCard.war_effort` <- `flavorText` in `assets/data/action_cards/action_cards.json` (alias `war_effort`)
- `actionCard.crisis` <- `flavorText` in `assets/data/action_cards/te_actioncards.json` (alias `crisis`)
- `actionCard.puppetsonastring` <- `flavorText` in `assets/data/action_cards/te_actioncards.json` (alias `puppetsonastring`)
- `relic.absol_nanoforge` <- `flavourText` in `assets/data/relics/absol.json` (alias `absol_nanoforge`; both sentences, asset paragraph break kept as `\n`)
- `planet.illusion` <- `flavourText` in `assets/planets/illusion.json`
- `planet.phantasm` <- `flavourText` in `assets/planets/phantasm.json`

Changed ids (`frontend/src/entities/lore/factionLore.ts`, field `lore` paragraphs; headings kept):

- `nekro` <- `lore` in `assets/data/factions/base.json` (alias `nekro`); 12 asset paragraphs (one existing paragraph split where the asset breaks)
- `bastion` <- `lore` in `assets/data/factions/te_factions.json` (alias `bastion`); 13 paragraphs
- `crimson` <- `lore` in `assets/data/factions/te_factions.json` (alias `crimson`); 12 paragraphs (dropped "Crimson Legionnaires were lost..." clause restored, one paragraph split)
- `deepwrought` <- `lore` in `assets/data/factions/te_factions.json` (alias `deepwrought`); 10 paragraphs (dropped Arbitrator/Ikatena passage restored); faction `quote` <- `quotes[0]` in the same file, chant only (`~Together~sing~...~death~`, author unchanged)
- `ralnel` <- `lore` in `assets/data/factions/te_factions.json` (alias `ralnel`); 7 paragraphs
- `letnev` <- `lore` in `assets/data/factions/base.json` (alias `letnev`); 8 paragraphs replacing the older lore (quote/author unchanged)
- `hacan` <- `lore` in `assets/data/factions/base.json` (alias `hacan`); 6 paragraphs replacing the older lore (quote/author unchanged)

Verification: a scripted comparison re-read both TS files and confirmed every entry above equals its asset
text (for the five factions: paragraphs plus the closing quote block, joined, equal the asset `lore`).

QA:

- `uv run pytest -q tests/test_gen_lore_template.py` - 6 passed.
- `npx tsc --noEmit -p tsconfig.app.json` (in `frontend/`) - no errors.
- `npx vitest --run src/entities/lore src/domains/chronicle src/pages/public/codex` (in `frontend/`) -
  43 passed, 1 failed. The failure is `FactionCodexPage.test.tsx:319`, which asserts the old Hacan lore
  (`/trade embargoes as punishment/`); that text no longer exists by design (Step 3). Updating that assertion
  is outside this ticket's scope (string values in the two lore files only) - left for the director/builder.

### Attempt 2

Rework per orchestrator instruction (user decided Hacan shows the current `assets/data/factions/base.json` lore):
changed only the assertion at `frontend/src/pages/public/codex/FactionCodexPage.test.tsx:319` from
`/trade embargoes as punishment/` to `/unfathomable fortunes were made by the increasingly powerful trading clans/`,
verbatim in the new `hacan` lore paragraph at `frontend/src/entities/lore/factionLore.ts:655` (single paragraph
text node). No lore files or other test content touched.

Anti-vacuity: temporarily reverted line 319 to the old regex (edit tool only) and ran
`npx vitest --run src/pages/public/codex/FactionCodexPage.test.tsx -t "shows the name heading"` -
FAIL (1) skipped (14): `Unable to find an element with the text: /trade embargoes as punishment/` at
`FactionCodexPage.test.tsx:319:25`. Restored the new phrase; green run below.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - TypeScript: No errors found (exit 0).
- `npx eslint src/pages/public/codex/FactionCodexPage.test.tsx` - ESLint: No issues found (exit 0).
- `npx vitest --run src/entities/lore src/domains/chronicle src/pages/public/codex` - PASS (44) FAIL (0) (exit 0).

### Orchestrator verification

- Reviewer (Muse Ember): VERDICT: APPROVE - 9 card entries and 7 faction lores verified programmatically against the assets; obsidian, asset typos and one-word swaps untouched.
- QA rerun: `test_gen_lore_template.py` 6 passed; `tsc` clean; vitest lore + chronicle + codex 44/44.
