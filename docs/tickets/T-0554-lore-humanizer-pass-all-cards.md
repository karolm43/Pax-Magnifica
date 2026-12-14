---
id: T-0554
title: Humanizer pass over all our lore texts - cards, PAX, factions, voice lines, chronicle, battles (Muse Ember, batches)
status: done
owner: orchestrator
scope: frontend
created: 2026-12-14
---

## Goal

Every lore text we wrote for the game reads well and does not sound machine-written. The orchestrator runs Muse Ember
`scribe` workers with the `humanizer` skill over all lore files in batches. Each worker keeps the meaning and facts,
fixes AI tells and flat wording, leaves official FFG text untouched, and flags anything it is unsure about for the
Opus check (T-0555).

## Context

- User decisions 2026-12-14: review the lore with the `humanizer` skill so it is good, including **everything we
  wrote** (not only cards); Muse Ember does the pass, Opus checks after; **official texts stay as they are**.
- Files (all in `frontend/src/entities/lore/`):
  - `cardLore.ts` (~1370 lines; maps per kind, `CARD_LORE` `:1360-1379`; header `:1-8`: one line per card
    `"id": "text", // Name`, start texts were copied from asset `flavourText`);
  - `paxLore.ts` (PAX cards; audit `docs/PAX_LORE_AUDIT.md` from `scripts/gen_lore_template.py --pax --write`);
  - `factionLore.ts` (`FACTION_LORE`: `quote`, `quoteAuthor`, `lore` as string or blocks - header `:1-30`);
  - `factionVoiceLines.ts` (`FACTION_VOICE_LINES`, `DEFAULT_VOICE_LINES`, short lines up to ~200 chars; header `:1-15`);
  - `chronicleLore.ts` (chronicle pools with placeholders `{A} {Ae} {B} {Be} {planet} {system} {obj} {law} {tech}
    {relic} {leader} {card} {n} {round} {ordinal}` - header `:1-14`);
  - `battleLore.ts` (`POOLS` with `{W} {L} {A} {D} {where} {lostL} {lostW} {typesL} {rounds}` - header `:1-12`).
- **Official text stays untouched (user decision):** an entry whose text equals the official `flavourText` of the same
  component in `assets/` (compare after trimming quotes / whitespace) is skipped; faction quotes and lore that come
  from official FFG material are skipped. Each worker lists skipped-as-official ids in the review file; when unsure
  whether a text is official, skip and flag it.
- Edit rules: same keys, ids, comments and structure; English; similar length (about +-30 %); every placeholder kept
  exactly; voice lines stay short and in character; no rules text, numbers or mechanics; no new canon facts the old
  text or the component name does not support. Empty slots stay empty (T-0553 fills only the DS ones).
- Batches: one file (or one map / faction range of a large file) per worker; never two workers on the same file at
  once; merge serially.
- Each worker appends to `+docs/audit/2026-12-14/LORE_REVIEW.md`: batch, file, range, changed count, skipped-official
  ids, flagged ids with a one-line reason.

## Steps

1. Orchestrator: list batches for the six files with line ranges; create `+docs/audit/2026-12-14/LORE_REVIEW.md` with
   the batch table.
2. Per batch: `scribe` (Muse Ember `#high`) loads the `humanizer` skill, rewrites only our own entries that need it,
   runs the QA below, reports counts; the orchestrator checks the diff (only string values changed, placeholders
   intact, official texts untouched).
3. After all batches: full QA, commits per file, PROGRESS entry.

## Done when

- All six files have been through a batch (table complete); official texts unchanged; flagged ids listed for T-0555.
- QA green; `git diff` shows only string values changed.

## QA

```bash
uv run pytest -q tests/test_gen_lore_template.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/entities/lore src/domains/chronicle src/domains/battle
```

## Out of scope

- Asset `flavourText` and any official text; `lookupLore.ts`, `typography.ts`; tutorial and What's new copy; any code.

## Result

- Nine batches (Muse Ember `scribe` + `humanizer`): B1-B3 `cardLore.ts` (13-318, 319-963, 964-1410), B4 `paxLore.ts`,
  B5-B6 `factionLore.ts` (1-1017, 1018-end), B7 `factionVoiceLines.ts`, B8 `chronicleLore.ts`, B9 `battleLore.ts`.
  Per-batch counts, skipped-official ids and flagged ids for T-0555 are in `docs/audit/2026-12-14/LORE_REVIEW.md`.
- Changed strings vs HEAD: cardLore 82, voice lines 25, chronicle 131, battle 111, factionLore 7 (Keleres variants
  only), paxLore 7. `docs/PAX_LORE_AUDIT.md` regenerated (`gen_lore_template.py --pax --write`, lore cells only).
- Official texts: 0 changed strings equal an asset `flavourText` (scripted check over all assets); near-official
  variants were skipped and flagged.
- Review round 1: CHANGES_REQUESTED (meaning drift in 6 cardLore entries, `{Ae}'s` after appositive epithets,
  ungrammatical voice lines, unclear battle losses). Attempt 2 restored 8 cardLore entries to HEAD and fixed the
  rest; review round 2: APPROVE.
- QA: `tests/test_gen_lore_template.py` 6 passed; `tsc` clean; vitest lore/chronicle/battle 470 passed.
- Open for T-0555: flagged near-official ids, garbled official-derived faction lore (nekro, bastion, ralnel, crimson,
  deepwrought), plural epithets (titans, muaat), `{typesL}` singular breaks (battle :82, :185), annihilation wording.
