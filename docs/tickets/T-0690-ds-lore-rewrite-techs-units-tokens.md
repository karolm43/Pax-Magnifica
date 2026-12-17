---
id: T-0690
title: Discordant Stars technology, unit, token and attachment lore rewritten from scratch (Opus + humanizer)
status: open
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

DS faction technologies, faction units (flagship, mech and the rest), tokens and attachments show a caption that
lets the player see the thing in use - the moment a gun fires, a hull launches, a token lands - in the voice of
the official cards, and the whole DS file reads as one body of work after T-0688..T-0690.

## Context

- **Name (user 2026-12-17):** the Mortheus hero is **Bayan**, never "Bayari" (current `facsimile` uses the
  typo); the whole-file read greps `Bayari` to zero.

- **Writer: `builder` on Opus** - `model: "claude-agent/opus#medium"`, `humanizer` skill loaded,
  `docs/LORE_STYLE.md` read in full first (its technology / unit / token sections are the brief). Block LORE-1,
  user request 2026-12-17: rewrite freely.
- File: `frontend/src/entities/lore/dsCardLore.ts` maps `technology` (lines 170-241 today, ~68), `unit`
  (404-500, ~93), `feature` (396-403, ~4), `attachment` (375-395, ~17).
- Facts: DS asset items (technologies, units, tokens, attachments; `source: "ds"`, Blue Reverie reworks in
  `blue_reverie` files - `uv run python scripts/lore_provenance.py --file dsCardLore --json` gives each id's
  component source) and `frontend/src/entities/lore/dsFactionLore.ts` (read only; names of people and places).
  Read the faction's leader / ability / note entries from T-0688 and T-0689 first: one voice per faction, no
  repeated images.
- Machine factions (Mirveda, Roh'Dhna, Bentor, Zelian) may use the log / transmission form where the guide says
  it fits - not as a default for every entry.
- No quotas (see T-0688 Context).
- Guard: `frontend/src/entities/lore/dsCardLore.test.ts`; keys, trailing comments and structure unchanged.
- Reviewer: Opus in a fresh session, blind test as defined in T-0688 Context (~20 entries from these maps + ~10
  official, shuffled, unlabelled), then a second unblinded read of 3 whole factions (all their DS entries) for
  faction voice and cross-entry repetition.
- Process (user decision 2026-12-17): early calibration (~20 entries, blind round) before the rest; batches with a
  whole-map read after each; see docs/LORE_STYLE.md §7.
- **Carried over from T-0689 (blind round 3, orchestrator 2026-12-17):** in `dsCardLore.ts` the ability / breakthrough /
  note maps still need: `collateralized_loans` (closer spells out the swap; strained speech tag), `arms_dealers`,
  `axisbt`, `probability_algorithms` (rules terms in the fiction: 'forbidden to cash them', 'until the end of the
  engagement', 'the next objective'), `cheiranbt` (fragment opener, 'brood/pens' repeated). Set-level: quote -> role tag ->
  quote shape; long runs of 'The <role> verb-ed' openers; closers on an office reacting; dry wit ahead of dread and
  zeal; no motto, log or signed-quote forms. T-0690's whole-file read fixes these in those maps too.

## Steps

1. Faction by faction: technologies, units, then the faction's tokens / attachments / features in
   `frontend/src/entities/lore/dsCardLore.ts` (keep an old value only if it passes the whole checklist).
2. Final whole-file read of `dsCardLore.ts` (all maps) for repeated openers, closers, images and simile shapes
   across factions and kinds; fix them wherever they are (string values only).
3. `+docs/audit/2026-12-17/lore/T-0690.md` - kept ids with one-line reasons, 8 before -> after pairs, and a
   short note on what the whole-file read changed in the T-0688 / T-0689 maps.

## Done when

- Every entry in these maps passes the guide checklist on the writer's read and the reviewer's sample; the
  whole-file read leaves no repeated opener / closer / image pattern the reviewer can point to.
- `dsCardLore.test.ts` green; diff shows string values only.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- Other lore files; lookup / coverage code; DS action cards and relics (not displayed yet).
