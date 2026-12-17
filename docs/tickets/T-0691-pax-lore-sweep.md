---
id: T-0691
title: PAX lore sweep - every PAX-only text we wrote reviewed against the official voice, bad ones rewritten (Opus + humanizer)
status: done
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

## Result

Changed files:
- `frontend/src/entities/lore/paxLore.ts`: 10 Absol entries rewritten (affirmation, emergency1-4, sites, limits, techquantumcore, unit plenaryorbital, relic absol_plenaryorbital); `absol_syncretone` / `absol_tyrantslament` emptied (keys kept) so the restored printed text in `cardLore.ts` shows; 4 new changed-card entries under official ids: promissoryNote `antivirus`, `favor`, `ragh`, technology `l4`. Rest kept.
- `frontend/src/entities/lore/cardLore.ts`: 58 scoped `ours` entries rewritten (Absol agendas, 4 BSP alliances, units, Absol relics, 16 Uncharted Space systems, 29 planets), 31 kept; 95 new (37 DS systems d01-d36, 55 DS home planets, relics `bsp_metalivoidarmaments` (ours), `bsp_metalivoidshielding` and `bsp_thesilverflame` (printed TE text verbatim)). Printed Absol flavour restored for `absol_shardofthethrone2`, `absol_syncretone`, `absol_tyrantslament` (typos/double spaces/italics dropped); `absol_shardofthethrone3` kept as ours (printed has "wothy" typo and repeats shard 1).
- `frontend/src/entities/lookup/relics.test.ts:66`: assertion pinned the old Shard (2) wording "Elder Qanoj"; now `"Qanoj watched the light"` (same intent: copy 2 reads its own lore). Neighbour file outside the ticket's list - flagged for review.
- `docs/PAX_LORE_AUDIT.md`: regenerated.
- `docs/audit/2026-12-17/lore/T-0691.md`: verdict table (id | kept/rewritten/new) + 8 before -> after pairs.

QA (run in this session):
- `uv run python scripts/lore_provenance.py`: diff vs baseline - cardLore relic official 21 -> 23, variant 2 -> 5, ours 8 -> 6; system ours 254 -> 291; planet ours 187 -> 242; paxLore promissoryNote 0 -> 3, technology 1 -> 2. All other rows identical. **Deviation from "counts identical"**: the official/variant rise comes only from published texts this ticket asked to add (bsp_metalivoidshielding, bsp_thesilverflame = official reprint match; Absol shard 2 / Syncretone / Tyrant's Lament = variant restore). No pre-existing official/variant entry was edited (every edited key was in the `ours` scope list).
- `uv run python scripts/gen_lore_template.py --pax --write`: wrote paxLore.ts (entries preserved) + PAX_LORE_AUDIT.md.
- `uv run pytest -q tests/test_gen_lore_template.py`: 6 passed.
- `npx tsc --noEmit -p tsconfig.app.json`: exit 0. `npx eslint src/entities/lore`: exit 0 (also `relics.test.ts`: clean).
- `npx vitest --run src/entities/lore`: 6 files, 36 tests passed (dsCardLore.test.ts green at run time).
- `npx vitest --run src/entities/lookup/relics.test.ts`: 3 passed (after the assertion update).
- Punctuation scan of all 169 added lines: no em/en dashes, double hyphens or curly quotes.

Relic check (every relic of an enabled official source or in `pax.json` resolves to non-empty lore, via `cardLore`/`paxLore`/`LORE_ALIASES`): 53 ids checked, all resolve except `enigmaticdevice` (`fake_relics.json`, source pok) - pre-existing gap, out of scope; lookup code untouched. The `bsp_metalivoid*` / `bsp_thesilverflame` gap reported in Context is closed by the new `cardLore.ts` entries (no aliases needed).

Skipped: full backend/frontend suites (text-only change; CPU screenshot sweep running).

### Anti-vacuity
Pure text change, no new behaviour. The only test touched (`relics.test.ts`) was observed red with the new lore and the old assertion (`expect(lores[1]).toContain("Elder Qanoj")` failed), then green after the assertion update - so it does read the shard-2 text.

Open questions:
- Accept the official/variant count increase above (the ticket required adding these published texts)?
- `enigmaticdevice` has no lore entry (official PoK fake relic) - separate ticket?
### Attempt 2

Blind round 1 follow-up. Open questions from attempt 1 answered by the user: the official/variant count rise is accepted; `enigmaticdevice` goes to the Backlog.

Changed: `frontend/src/entities/lore/cardLore.ts` only (57 system/planet string values: 34 systems, 23 planets; ids, comments and structure unchanged); `docs/audit/2026-12-17/lore/T-0691.md` (new "Attempt 2" section: scope, templates broken up, named-place check, the 57 ids, before -> after for the 5 flagged entries). `paxLore.ts` unchanged, so `PAX_LORE_AUDIT.md` was not regenerated.

- Flagged entries reworked: `debrbrae` (keeps the long landing fields as the fact that turns the line), `avicenna`, `vioss` (pencil-circle ending kept, triad gone), `d115`, `d108` (no traffic or lingering-visitor idea).
- Whole-scope read (DS d01-d36, DS home planets, US d100-d123 and their planets): broke the setting + "crews/pilots do X" ending (now speech, sensor or survey logs, a traffic notice, a cargo manifest, an unsigned note, or a closing fact), visitors-stay closers, negative-universal openers, sky/scenery openers and trait triads; no repeated two-word opener left in scope. Entries the blind round called clean and one-fact-turn entries kept.
- Named places: "Lazax training" / "Ichal Nebula" (Hope's End) and "Sumerian Station" are sourced in `assets/planets/hopesend.json` and `assets/planets/arcturus.json` flavourText, and occur only in 53/66/arcturus/hopesend (T-0695 scope, untouched). No unsourced named place in this ticket's scope.

QA (this session):
- `uv run python scripts/lore_provenance.py`: identical to attempt 1 (no row changed).
- `npx tsc --noEmit -p tsconfig.app.json`: exit 0. `npx eslint src/entities/lore`: exit 0.
- `npx vitest --run src/entities/lore src/entities/lookup/relics.test.ts`: 7 files, 39 tests passed.
- Punctuation scan of all 179 added lines: no dashes, double hyphens or curly quotes. Pattern scan: remaining hits are reviewed false positives or blind-round-clean entries (moln, sanvit, dorvok).
- Skipped: generator run and test (paxLore.ts unchanged), full suites (text only).

Anti-vacuity: text-only rework, no behaviour change.

### Attempt 3

Blind round 2 follow-up, last rework round. Re-read `docs/LORE_STYLE.md` §4 (System, Planet, Unit, Agenda) and §7 (process rules, set-level template list).

Changed: `frontend/src/entities/lore/paxLore.ts` (5 values: agendas `absol_spending`, `absol_pax`, `absol_limits`, `absol_emergency4`; unit `plenaryorbital`); `frontend/src/entities/lore/cardLore.ts` (28 values: agenda `absol_limits`, unit `plenaryorbital`, systems d01 d06 d36 d102 d106 d108 d112 d114 d116 d118, planets echo demis detic drah hau vess zarr rhune debrbrae larred troac delmor kjalengard louk susuros chrion); `docs/PAX_LORE_AUDIT.md` (regenerated); `docs/audit/2026-12-17/lore/T-0691.md` ("Attempt 3" section with before -> after for the flagged entries). Ids, comments and structure unchanged.

- All six flagged changed entries reworked (d36, plenaryorbital, demis, detic, echo, d01).
- Flagged kept entries: `absol_spending` and `absol_pax` (paxLore) moved out of the chamber; `absol_limits` rewritten in both files. `frln1` is published PoK text (provenance `official`), left unchanged. `druaa` is the printed base-game Druaa flavour (system 09, class `official`, T-0695 scope), left unchanged.
- Set-level: setting + locals/crews endings, faction habit + dry closer, negative-universal closer, claims/owners/contract motifs and repeated "Every" openers broken up; registers moved toward dread, warmth and cold military.
- Uncharted Space brought to §4: invented garrison, tax assessors, traffic offices, notice/liability, patrol orders, Council budget, governor, the fleet that never came (debrbrae) and the yard's history (larred) removed.
- Invented-history check: `hau` and `demis` sourced in `dsFactionLore.ts` (Bentor vault manifests and Vaden syndicates; Augur underground cities and observatories); `zarr` and `inan` carry no history; `detic` was unsourced and is replaced.

QA (this session):
- `uv run python scripts/lore_provenance.py`: identical to attempt 1.
- `uv run python scripts/gen_lore_template.py --pax --write`: wrote paxLore.ts (new texts verified preserved) and PAX_LORE_AUDIT.md.
- `uv run pytest -q tests/test_gen_lore_template.py tests/test_tickets.py`: 12 passed.
- `npx tsc --noEmit -p tsconfig.app.json`: exit 0. `npx eslint src/entities/lore`: exit 0.
- `npx vitest --run src/entities/lore src/entities/lookup/relics.test.ts`: 7 files, 39 tests passed.
- Punctuation scan of all 181 added lines: clean. Pattern scan: no repeated two-word openers; one "Every" opener left in scope (d13); remaining hits are false positives or blind-round-clean entries (moln, sanvit, dorvok, silence, prism).
- Skipped: full suites (text only).

Anti-vacuity: text-only rework, no behaviour change.
