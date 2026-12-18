---
id: T-0693
title: Official-game lore we wrote for technologies and units reviewed, failures rewritten (Opus + humanizer)
status: open
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In an official game, the captions we wrote for technologies (generic and faction) and units (generic, faction
units, flagships, mechs) read like printed TI4 flavour - the thing seen in use. Good entries stay; weak ones are
rewritten.

## Context

- **Writer: `builder` on Opus** - `model: "claude-agent/opus#medium"`, `humanizer` skill loaded,
  `docs/LORE_STYLE.md` read in full first. Block LORE-1, user request 2026-12-17.
- **Scope** - `frontend/src/entities/lore/cardLore.ts`, provenance `ours`, component class `official` /
  `unknown`, kinds `technology` (~95) and `unit` (~92):
  `uv run python scripts/lore_provenance.py --file cardLore --kind technology --provenance ours --json`
  (same for `unit`). Variant-component entries belong to T-0691; leave them.
- **Review, then rewrite.** The director's sample: Gravity Drive ("Space folded ten kilometers ahead...") is the
  bar; Sling Relay, Destroyer II and several flagships are long, adjective-heavy single sentences that describe
  rather than show. Rewrite every failure; keep passes.
- Facts: component texts in `assets/data/**`, faction lore in `frontend/src/entities/lore/factionLore.ts`
  (read only). Read the T-0692 entries of the same faction first so a faction keeps one voice.
- Guards and reviewer: as in T-0692 (string values only; reviewer not Opus, 25 rewritten + 5 kept, checklist,
  flags only).
- Process (user decision 2026-12-17): early calibration (~20 entries, blind round) before the rest; batches with a
  whole-map read after each; see docs/LORE_STYLE.md §7.
- **Carried over from T-0692 (blind rounds 1-3, orchestrator 2026-12-18):** templates the blind reviewer kept
  finding in `cardLore.ts` - check every batch for them from the start: time-span hinges ("eleven days", "For
  years", "By the time ..."); the interrupted-action hinge ("had not finished ... when", "was still ... when",
  "before X had finished"); "the ones behind found ... already" consequences; a "which of the two did it" joke
  per faction; council chamber + delegates reacting; habit statement + dry closer; ~half dry-wit endings (zeal,
  cold military and dread were missing); "The + noun + past verb" openers (still ~30% after T-0692); almost every
  entry third-person past narration (use overheard lines, inscriptions, signed quotes, observer asides where they
  fit); machine logs must not restate the card rule in system jargon; American spelling. Residual T-0692 flags:
  `bmf`, `creuss_gate`, `reclamation`, `terragenesis` still turn on "found". Name-check every proper noun against
  `factionLore.ts` / `assets/` before the blind round (T-0692 removed "the Core", an Empyrean "gloved hand",
  "Custodian Chronicle", "Plateau Imperia", "First Empire").

## Steps

1. `frontend/src/entities/lore/cardLore.ts` - review and rewrite the in-scope `technology` entries (generic
   first, then faction by faction).
2. Same for `unit` (generic units, then faction units, flagships, mechs).
3. Whole-kind read for repeated openers / closers / shapes; fix.
4. `+docs/audit/2026-12-17/lore/T-0693.md` - verdict table, 8 before -> after pairs.

## Done when

- Every in-scope entry passes the guide checklist; printed entries unchanged (script counts identical).
- Lore vitest green; diff shows string values only.

## QA

```bash
uv run python scripts/lore_provenance.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- Every other kind and lore file (T-0691, T-0692, T-0694, T-0695, T-0688..T-0690).
