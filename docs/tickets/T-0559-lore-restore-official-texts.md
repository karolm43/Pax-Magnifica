---
id: T-0559
title: Restore official lore texts that drifted from the assets (cards, planets, five faction lores, Letnev and Hacan current lore)
status: open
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
