---
id: T-0691
title: PAX lore sweep - every PAX-only text we wrote reviewed against the official voice, bad ones rewritten (Opus + humanizer)
status: open
owner: builder
scope: mixed
created: 2026-12-17
---

## Goal

In a PAX game every caption we wrote ourselves - PAX-only cards (Absol agendas and relics, Black Spectrum
additions), Discordant Stars systems and planets - reads like printed TI4 flavour. Published variant flavour
(Black Spectrum, Absol, DS action cards) stays as printed. Where a PAX card changed so much that the official
lore it still shows now contradicts it, it gets its own PAX text.

## Context

- **Writer: `builder` on Opus** - `model: "claude-agent/opus#medium"`, `humanizer` skill loaded,
  `docs/LORE_STYLE.md` (T-0687) read in full first. Block LORE-1, user request 2026-12-17 ("a full sweep of the
  PAX lore; throw out anything you judge bad").
- **Scope (exact lists from the T-0686 script):**
  - `frontend/src/entities/lore/paxLore.ts` - every non-empty value
    (`uv run python scripts/lore_provenance.py --file paxLore --provenance ours`).
  - `frontend/src/entities/lore/cardLore.ts` - entries whose text is ours **and** whose component is a variant:
    `uv run python scripts/lore_provenance.py --file cardLore --provenance ours --component-class variant`
    (DS tiles and planets from T-0553, `absol_*` / `bsp_*` relics and other PAX-only ids we wrote, e.g.
    `absol_tyrantslament`, `absol_plenaryorbital`, `absol_syncretone`, `absol_shardofthethrone2`/`3`).
    If the script reports `unknown` component class for DS systems/planets, resolve them via
    `assets/systems/*.json` and say so in `## Result`.
  - **User request 2026-12-17:** review the systems and planets of both Discordant Stars (`source: ds`) and
    Uncharted Space (`source: uncharted_space`, e.g. `assets/systems/d104.json`, `d118.json`, `d119.json`).
    Orchestrator check 2026-12-17: `cardLore.ts` has system lore for all 24 Uncharted Space tiles (`d100`..`d123`),
    these are reviewed and rewritten where weak. `assets/systems/d01`..`d34` are the 34 DS faction home systems
    and `d35a`/`d35b`/`d36` DS anomaly tiles (asteroids / supernova); none has system lore. User decision
    2026-12-17: write system lore for all 37 (`d01`..`d34`, `d35a`, `d35b`, `d36`) and planet lore for every DS
    home planet that the lore lookup does not resolve yet; facts from the tile JSON and
    `frontend/src/entities/lore/dsFactionLore.ts` (read only). Check how `lookupLore.ts` resolves system ids
    (`d01` vs aliases) and add the entries where the lookup finds them; report any lookup gap in `## Result`
    instead of changing `lookupLore.ts`.
  - **Relics (user 2026-12-17, "some relics are new"):** orchestrator check found PAX relics in
    `assets/config/pax.json` with no lore entry at all: `bsp_metalivoidarmaments` (no printed flavour -> write
    ours), `bsp_metalivoidshielding` (has printed `flavorText` -> add it verbatim, provenance `variant`),
    `bsp_thesilverflame` (check whether the lookup falls back to `thesilverflame`; if not, add the published
    text verbatim when it is a reprint). Also review the Absol relic entries whose text is ours
    (`absol_luxarchtreatise`, `absol_plenaryorbital`, `absol_syncretone`, `absol_tyrantslament`,
    `absol_shardofthethrone2`/`3`; `edited_published: true` - compare with Absol's printed flavour and restore it
    where it is better, as the T-0687 Result says for Syncretone). Re-run the relic check at the end: every relic
    in an official source or in `pax.json` resolves to lore.
  - Never touch an entry with provenance `official` or `variant` (published text).
- **Review, then rewrite.** Unlike the DS leader file, this text is uneven (the director's sample: the Absol
  agenda entries in `paxLore.ts` are mostly sound scenes; some planet / system texts are generic). Read each
  entry against the guide checklist; rewrite every one that fails; keep the ones that pass.
- **Changed PAX cards still showing official lore.** `docs/PAX_LORE_AUDIT.md` (generated) lists PAX cards
  without PAX lore, with the change class and both texts. For the "mostly new" / "partly changed" rows read the
  shown lore against the PAX card text; only where the lore now contradicts the card, add a `paxLore.ts` entry
  under the official id (the file header explains keys). Leave every other row alone - official lore on an
  errata card is correct.
- Facts: PAX card texts in `assets/data/**` (sources `absol`, `black_spectrum`, `ds`, ...), system / planet
  data in `assets/systems/**`, DS faction lore `frontend/src/entities/lore/dsFactionLore.ts` (read only).
- After editing `paxLore.ts`, regenerate the audit: `uv run python scripts/gen_lore_template.py --pax --write`
  (rewrites `docs/PAX_LORE_AUDIT.md`; never edit it by hand). `tests/test_gen_lore_template.py` must stay green.
- Guards: `frontend/src/entities/lore/paxLore.test.ts`, `frontend/src/entities/lore/lookupLore.test.ts`; keys,
  trailing comments and structure unchanged except new `paxLore.ts` entries.
- Reviewer: Opus in a fresh session, blind test as defined in T-0688 Context (~15 changed + ~5 kept entries +
  ~10 official, shuffled, unlabelled). Starts only after the user's T-0688 checkpoint.

## Steps

1. `frontend/src/entities/lore/paxLore.ts` - review every entry; rewrite failures.
2. `frontend/src/entities/lore/cardLore.ts` - the variant/ours entries listed by the script; rewrite failures
   (string values only).
3. `paxLore.ts` - new entries only where `docs/PAX_LORE_AUDIT.md` shows official lore contradicting a changed
   PAX card.
4. Regenerate `docs/PAX_LORE_AUDIT.md` with the command above.
5. `+docs/audit/2026-12-17/lore/T-0691.md` - per-entry verdict table (id | kept / rewritten / new) and 8
   before -> after pairs.

## Done when

- Every PAX-only text we wrote passes the guide checklist; no published (`official` / `variant`) text changed
  (`uv run python scripts/lore_provenance.py` counts for `official` and `variant` identical before and after).
- `docs/PAX_LORE_AUDIT.md` regenerated; lore vitest and the generator test green.

## QA

```bash
uv run python scripts/lore_provenance.py
uv run python scripts/gen_lore_template.py --pax --write
uv run pytest -q tests/test_gen_lore_template.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- `dsCardLore.ts` (T-0688..T-0690); official-game entries of `cardLore.ts` (T-0692..T-0695); published texts;
  lookup code; `docs/PAX_COVERAGE.md`.
