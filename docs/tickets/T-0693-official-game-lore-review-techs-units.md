---
id: T-0693
title: Official-game lore we wrote for technologies and units reviewed, failures rewritten (Opus + humanizer)
status: done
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

## Result

Calibration run only (LORE_STYLE §7): 20 entries reviewed, 15 rewritten, 5 kept. Stopped for the blind round.
The other ~165 in-scope entries are untouched. Changed file: `frontend/src/entities/lore/cardLore.ts` (15 lines,
string values only; ids and trailing comments unchanged).

### Calibration batch

| id | kind | verdict | reason |
|---|---|---|---|
| `gd` | tech, generic | kept | the director's bar: one moment, a physical lurch |
| `subatomic` | tech, Crimson | kept | single physical image, no rules words |
| `hm` | tech, generic | kept | one-line field note with a hard number (two hours' sleep) |
| `sr` | tech, generic | rewritten | long adjective chain describing rails; now the yard foreman's line, ending on the wet paint |
| `dd2` | tech, generic | rewritten | spec sheet ("quad-mounted flak batteries", "screen-breakers"); now cold in medias res from the fighter side |
| `cv2` | tech, generic | rewritten | spec sheet; now chalked squadron numbers (four to six) plus an inscription |
| `da` | tech, generic | rewritten | engineering paragraph about how the plating flexes; now two damage-control reports, a salvo apart |
| `is` | tech, L1Z1X | rewritten | "First Empire" (removed in T-0692, unsourced) and a rules restatement; now dread: no prototypes, an answer "remembered" in the Mindnet |
| `htp` | tech, Winnu | rewritten | Berekon's quote restated the swap rule; now an assessor's ledger and the governor silenced by the Lazax seal |
| `tcs` | tech, Nomad | rewritten | habit statement + dry closer (flagged template); now Artuno woken by a note in his own hand dated tomorrow |
| `dt2` | tech, Cabal | rewritten | "toward the Core" (removed name) and descriptive haze; now a picket log: ten minutes, hulls still wet |
| `infantry` | unit, generic | kept | short motto, fits the unit voice |
| `keleres_mech` | unit, Keleres | kept | the guide's own "current" example for units |
| `carrier` | unit, generic | rewritten | spec sheet; now the loadmaster's manifest (capacity shown obliquely) |
| `destroyer` | unit, generic | rewritten | spec sheet; now warmth: *Mother* painted over the hull number |
| `sol_carrier` | unit, Sol | rewritten | "backbone of every Sol expedition" summary; now zeal: four companies singing before the drop |
| `mahact_flagship` | unit, Mahact | rewritten | "First Empire bronze" (unsourced) and a description; now the gene-sorcerer's contempt for an admiral who never knelt (ties to the fleet-pool condition) |
| `xxcha_flagship` | unit, Xxcha | rewritten | character sheet of Qanoj; now a signed Letnev patrol report about fire from the next system |
| `winnu_flagship` | unit, Winnu | rewritten | "First Empire" and "the fiercer its batteries burn" description; now a cold exchange: twenty-two hulls, load twenty-two |
| `crimson_destroyer` | unit, Crimson | rewritten | "the Core cruisers" (removed name) and a spec opener; now the Exile leaving a red breach behind the convoy |

Name check (against `factionLore.ts` and `assets/`): Mindnet, Hylar and Jol-Nar (L1Z1X/Jol-Nar lore), Lazax
seal (Winnu lore), Artuno (official Nomad agent), *Arvicon Rex*, *Salai Sai Corian* (unit assets), Federation
(Sol), Exile (Crimson unit asset). No invented proper nouns; "DD-114" is a hull number, not a name. Carried-over
templates checked: no time-span or interrupted-action hinge, no council chamber, no "found ... already", no
"which of the two". Openers vary: 6 speech, 0 "The + noun + verb". Registers: cold (dd2, da, dt2,
winnu_flagship), dread (is, tcs, crimson_destroyer), tyranny (mahact_flagship), zeal (sol_carrier), warmth
(destroyer), wit (sr, cv2, carrier, htp, xxcha_flagship).

### Calibration notes (blind round)

Blind round (Opus #high, orchestrator 2026-12-18): CHANGES_REQUESTED.

Rewrite:
- `infantry` (kept): unsaid motto "Orbital fleets win the sky; rifle squads in the mud keep the world." - no
  speaker, no turn, any faction.
- `winnu_flagship`: "How many hulls, not counting fighters?" reads the dice rule aloud; first quote has no speaker.
- `hm` (kept): spec-sheet line "Synthetic enzymes cut the command staff's sleep to two hours a day." - no
  observer, no consequence.
- `is`: four proper nouns, Jol-Nar and Hylar the same people twice; end on "There were none." (drop the
  explaining sentence).
- `cv2`: "Six squadron numbers... where there had only ever been four" = capacity stat; third carrier-cargo
  entry; italic chalk-note closer copies `tcs`.
- `dt2`: unclear "every hull still wet" (echoes `sr` "paint's still wet"), stock "too dense to count", clock
  hinge "0400... 0410", tear image echoes `crimson_destroyer`.

Borderline, fix lightly: `sol_carrier` ("the Advanced Carrier" card name as a ship), `crimson_destroyer`
(verify "the Exile" source; trailing "humming"), `sr` (copies the §4 Sarween yard-boss model; wet paint), `htp`
(stock "opened her mouth... closed it again", "figure" twice). Also `destroyer` "DD-114" reads Earth-navy -
change.

Rules for the rest:
1. No numbers that match a card stat (capacity, dice, range, cost, hits); per batch max one number opener and
   max two number-turned lines.
2. One angle per unit family; never write unit I/II as a stat before/after; carrier cargo angle used up.
3. Retire: wet paint/hulls, sleep/two hours, tears in space, written notes/chalk/paint as closing turn (max one
   document closer per batch).
4. Report-and-terse-reply scene max once per batch; stop addressing "Admiral" by default; each ~12 batch has at
   least one dread, one zeal, one non-military warmth entry.
5. Technology field notes need a witness and a consequence (someone hurt, cheated or surprised by it); end on
   that beat, never an explaining sentence after a landed closer.
Plus the T-0692 carry-over list in `## Context`.

### QA (calibration run)

- `uv run python scripts/lore_provenance.py`: output byte-identical before and after (`cardLore technology 0/0/95`,
  `unit 0/0/92`; printed counts unchanged).
- `npx tsc --noEmit -p tsconfig.app.json`: 2 errors, both in `src/domains/settings/components/SettingsModal.tsx`
  (TS6133 unused `Button`, TS6192 unused imports). That file belongs to the parallel UI-scale lane; none are in
  `entities/lore`. Not fixed.
- `npx eslint src/entities/lore`: clean.
- `npx vitest --run src/entities/lore`: 6 files, 36 tests passed.
- Anti-vacuity: not applicable (string-only content change, no behavior).

### Full run (after the blind round)

- Calibration notes applied: `infantry`, `winnu_flagship`, `hm`, `is` (ends on "There were none."), `cv2`, `dt2`
  rewritten; `sol_carrier`, `crimson_destroyer` ("Exile" is the unit name in `te_units.json`; trailing "humming"
  gone), `sr`, `htp`, `destroyer` (no hull number) fixed.
- All 184 in-scope entries reviewed (95 technology, 89 unit): 172 rewritten, 12 kept (`gd`, `subatomic`, `gr`,
  `mc`, `mi`, `sc`, `parasite-firm`, `nf`, `exo2`, `dxa`, `keleres_mech`, `nekro_mech`). Note: the `ds` (Dimensional
  Splicer), `mr` (Magmus Reactor), `sar` and `helios2` technology keys also exist in other sections of the file;
  only the lines inside `const technology` / `const unit` were edited.
- 13 batches of about a dozen, each with at least one dread, one zeal and one non-military warmth entry, at most
  one number opener and one document closer. Rules 1-5 applied: no stat numbers; one angle per unit family, no
  I/II before-and-after; wet paint, sleep, tears in space and chalk closers retired; no default "Admiral".
- Whole-kind read (scripted counts + top-to-bottom read): Letnev as victim 16 -> 8, Hacan 12 -> 6; "morning"
  10 -> 4; time hinges removed ("a week later", "by morning", "spent the next week"); "already" 0, "found" 0;
  quoted-line openers 42/184, "The + noun + past verb" 21/184 (11%); duplicate shapes fixed (`is`/`vax`,
  two "Fighter pilots" openers, four chaplains). Yin's third suicide speech (`ic`, `yin_flagship` vs `devotion`)
  and the Naaz partner joke (`naaz_voltron` vs `naazbt`) removed.
- Audit file: `docs/audit/2026-12-17/lore/T-0693.md` (process, sources, 8 before -> after pairs, verdict table
  for all 184).

### QA (full run)

- `uv run python scripts/lore_provenance.py`: output byte-identical to the pre-ticket snapshot (`COUNTS IDENTICAL`).
- `git diff --numstat cardLore.ts`: 172/172 lines, every changed line a `"id": "...", // Name` value line.
- `npx tsc --noEmit -p tsconfig.app.json`: clean this run (the earlier SettingsModal errors are gone).
- `npx eslint src/entities/lore`: clean.
- `npx vitest --run src/entities/lore`: 6 files, 36 tests passed.
- Anti-vacuity: not applicable (content-only change).

### Final blind round

Opus #high, CHANGES_REQUESTED (2 of 6 flags hit printed entries, left alone). Targeted fixes, string values only:

- Rewritten: `radical` (Ta Zern hands the stylus to the student who spotted the flaw; no evening turn), `sr`
  (one destroyer more than counted, firing first; logic fixed), `mc` (was kept; trade-goods stat in spec voice ->
  Moll Primus shipwrights' gold price), `naaz_mech_space` (no shout or deflection, no Mentak foil -> the mech's
  fist), `bastion_flagship` (no "Every" opener, no gunners closer -> lamps from freed worlds, one a jam jar) and
  `spacedock` (no "Every", no crews closer). "Egeiro" is sourced: "The Egeiro" in `assets/data/units/te_units.json`.
- (a) "Every" sweep: 21 entries -> 1 (`l4` "Every screen"); cut in `asc`, `gls`, `hm`, `lw2`, `md`, `ng`, `nf`,
  `mi`, `sar`, `vpw`, `cruiser`, `arborec_mech`, `muaat_warsun`, `titans_cruiser`, `firmament_mech`,
  `sol_flagship`, `sardakk_dreadnought`, `sr`, `mc`, plus the two openers above. ("everything" stays in 3.)
- (b) Quote answered by a one-line deflection: kept in two (`naaz_mech`, `linkship2`); `ghost_flagship` (crew
  facing the Gate's light at each change of watch), `naaz_mech_space` and `ff2` (deck crew waiting up for the
  fighters) rewritten. `pm` is one speaker, no reply; left.
- (c) Withheld/silence closers varied: `dt2` (hull folded), `vax` (Universities file for the patent), `det`
  (hair gone white), `naalu_mech_te` (guards bring it tea), `argent_flagship` (first time in forty years),
  `ghost_flagship`. Left: `it`, `crimson_flagship`, `mentak_flagship`, `cr2`, `vtx`.
- (d) Registers: plain warmth (`radical`, `bastion_flagship`, `ff2`, `naalu_mech_te`), black political comedy
  (`gr`, `vax`, `mc`).
- (e) Foils: Mentak as victim 3 -> 0 (`dn2` Winnu, `vtx` Keleres, `naaz_mech_space` none); Letnev 8 -> 5 (`qdn`
  Sol, `ic` Naalu, `dt2` Hacan; the five left are Letnev-vs-Mentak/Xxcha lore or a signed quote). "trench" only in
  `dxa` (kept) and `lw2`'s signature (`vpw`, `yin_mech` reworded).
- (f) `gr`: "a voice not entirely his" (echo of printed `yssarilagent`) -> he asks his aide how he voted.

QA (final): `lore_provenance.py` byte-identical (`COUNTS IDENTICAL`); `git diff --numstat cardLore.ts` 176/176,
0 non-value lines (8 entries untouched: `gd`, `subatomic`, `sc`, `parasite-firm`, `exo2`, `dxa`, `keleres_mech`,
`nekro_mech`; `gr`, `nf`, `mi` lightly edited); `tsc --noEmit -p tsconfig.app.json` clean; `eslint
src/entities/lore` clean; `vitest --run src/entities/lore` 6 files / 36 tests passed.
