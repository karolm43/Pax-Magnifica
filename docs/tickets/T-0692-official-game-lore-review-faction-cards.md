---
id: T-0692
title: Official-game lore we wrote for faction cards (abilities, breakthroughs, promissory notes, leaders) reviewed, failures rewritten (Opus + humanizer)
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In an official (non-PAX) game, the captions we wrote for faction abilities, breakthroughs, promissory notes and
the few leaders without printed flavour read like printed TI4 flavour. Good entries stay; weak ones are
rewritten; printed flavour is never touched.

## Context

- **Writer: `builder` on Opus** - `model: "claude-agent/opus#medium"`, `humanizer` skill loaded,
  `docs/LORE_STYLE.md` (T-0687) read in full first. Block LORE-1, user request 2026-12-17 ("in the official game,
  review what we added and let me know").
- **Scope** - `frontend/src/entities/lore/cardLore.ts`, entries with provenance `ours` and component class
  `official` (or `unknown` when the id is an official faction component), kinds `ability` (~73),
  `breakthrough` (~31), `promissoryNote` (~49), `leader` (~6):
  `uv run python scripts/lore_provenance.py --file cardLore --kind <kind> --provenance ours --json`.
  Entries flagged `edited_published` (an id with printed flavour whose text differs - T-0559 restored most of
  them) are **listed in the report, not rewritten**: the user decided 2026-12-14 that official texts stay.
- **Review, then rewrite.** This text is better than the DS file (the director's sample found strong ones:
  Imperia (Mahact), Fealty Uplink, Amalgamation, Sever) but uneven (long two-scene notes such as Fires of the
  Gashlai, résumé-voice abilities). Rewrite every entry that fails the guide checklist; keep the rest.
- Facts: the component text in `assets/data/**` and the faction lore in
  `frontend/src/entities/lore/factionLore.ts` (read only). Named people and places only from those.
- Guards: `frontend/src/entities/lore/lookupLore.test.ts` and the other lore tests; keys, trailing comments and
  structure unchanged; string values only.
- Reviewer: Opus in a fresh session, blind test as defined in T-0688 Context (~15 rewritten + ~5 kept entries
  + ~10 official leader / action-card entries, shuffled, unlabelled).
- Process (user decision 2026-12-17): early calibration (~20 entries, blind round) before the rest; batches with a
  whole-map read after each; see docs/LORE_STYLE.md §7.

## Steps

1. Faction by faction: read the faction's printed leader flavour (provenance `official`) first so its voice
   carries; then review and rewrite the in-scope entries in `frontend/src/entities/lore/cardLore.ts`.
2. Whole-kind read of each kind for repeated openers / closers / shapes; fix.
3. `+docs/audit/2026-12-17/lore/T-0692.md` - verdict table (id | kept / rewritten | one-line reason), the
   `edited_published` list, 8 before -> after pairs.

## Done when

- Every in-scope entry passes the guide checklist; printed (`official` / `variant`) entries unchanged
  (script counts identical before and after).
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

- Technologies and units (T-0693); agendas, objectives, relics, explorations and the rest (T-0694); systems and
  planets (T-0695); `paxLore.ts`, `dsCardLore.ts`, `factionLore.ts`, voice lines, chronicle, battle lore.

## Result

Full scope done (calibration, blind round, full pass, final blind round attempt 2, blind round 3). 143 in-scope
entries (73 abilities, 31 breakthroughs, 39 official promissory notes): 100 rewritten, 43 kept. Every verdict with a reason, the
`edited_published` list and 8 before/after pairs are in `docs/audit/2026-12-17/lore/T-0692.md`. The verdict
table there comes from a diff of the original text against the current file, so kept/rewritten matches the
actual change.

Changed files: `frontend/src/entities/lore/cardLore.ts` (100 string values; `git diff --numstat` shows 100/100,
and a check on every changed line found no non-string change), `docs/audit/2026-12-17/lore/T-0692.md` (new).

### Calibration notes (blind round)

The blind round on the calibration batch came back CHANGES_REQUESTED. The full pass used these rules:

1. At most 1 paperwork object (ledger, register, roster, signature, clerk, contract, seal) per ~12 entries.
2. A rival faction as a foil in at most 1 entry in 6.
3. Each prop and each named person used once per batch; check one-liners against the existing ones (`sever`
   was a near-twin of `l1z1xbt`).
4. Every batch has warmth, faith/zeal, cold military and dread; no more than 4 dry-wit entries in a row; vary the
   short quote -> "X said" + gesture -> quip shape.
5. No fragments outside a motto or inscription; logs only for machine or broadcast voices; a source for every
   proper noun; one place per entry; no triads.

Attempt 2 on the calibration batch: `greyfire`, `armada`, `crafty`, `gashlai_physiology` (`fires` kept), `sever`
and `versatile` rewritten as asked. `hubris`, `firmamentbt`, `ms`, `the_company` and `xxchabt` were rewritten to
remove paperwork and rival foils, and `keleresbt` and `scepter` to remove triads. Source check: gerr root
(Xxcha), Haarsath (Yssaril), Churchill Prima (Sol), Sharsiss and "cadre leaders" (Firmament), "monastery of
Lucas" (Yin) and "The Golden Emissaries" (Mahact) are all in `factionLore.ts`. Haarsath and the Monastery are no
longer used.

### Full pass

- Batches: calibration attempt 2 (13), abilities A-L (18), abilities M-Z (32 plus 3 left over), breakthroughs and
  promissory notes (27 plus 2 Keleres abilities). After each batch I did a whole-map read with a script that
  lists every in-scope opening and flags repeated first words and props. Fix rounds after those reads: 14
  opening changes (a run of "The ..." openings, "Three ..." x3, "Nobody ..." x2) and 16 shape changes (four
  "inexplicable compulsion" endings, four "By the end of the ..." closers, "three" x8, "black-winged" x2,
  "within the hour" x2, too many admirals, a run of "The ..." openings in the promissory notes). A final check measured the longest
  run of "The ..." openings per kind and found 9 in the promissory notes; 4 more openings were changed, so the
  longest run is now 4 (abilities), 3 (promissory notes) and 2 (breakthroughs).
- Nomad: `nomadbt` now names the Nomad instead of saying "he". `future_sight` already had no pronoun.
- Letnev: `munitions`, `war_funding` and `letnevbt` no longer share the "officer barks an order" shape (the
  harvest that paid for the shells, a loan with one condition, Farran's line firing on one count).
- Contradictions removed: `survivalinstinct` (the ships fled; the card moves them in), `empyreanbt` (said
  "highway"; the tether blocks adjacency), `sorrow` ("older than the Council"), `the_company` ("whose face none of
  them have ever seen"). Unsourced names removed: "Custodian Chronicle" (`dark_whispers`), "Plateau Imperia" and
  "First Empire" (`mahactbt`).
- Keleres: each Tribunii appears only on their own rider; `laws_order` and `council_patronage` name no one.
- Nekro: logs kept only for `galactic_threat`, `nekrobt` and `antivirus`. `propagation` and
  `technological_singularity` became scenes.

### Final blind round

Opus #high on 15 rewritten + 5 kept + 10 official entries: CHANGES_REQUESTED. Attempt 2 (41 string values):

- Named entries rewritten: `terraform` and `obsidianbt` (both kept before), `stymie` (dangling participle),
  `fabrication` (habit + partner joke), `versatile` (dusk/dawn turn, now Sol's "children of Jord" order with a
  reserve squadron moving in), `riderx` (no name opener, no silent vote; Myrr calls the motion from an analyst's
  report), `firmamentbt` (the savings visibly pay for Tallin's warships), `blood_pact` (black glass sphere).
- Sources checked in `factionLore.ts`: Sharsiss (he), Cronos, Tallin (Firmament); Acheron (Cabal and Mahact
  lore); Odlynn Myrr (Tribunii, line 1648); "children of Jord" (Sol quote, line 712). "The Core" and the
  Empyrean "gloved hand" have no source and are gone.
- (a) Time-span hinges: about 30 entries turned on a duration or "By the time"; 26 were rewritten to turn on an
  object, a line or an action. 6 still use one (`nanolink`, `<color>_ps`, `arborecbt`, `assimilate`,
  `marionettes`, `survivalinstinct`); other time words are passing mentions.
- (b) Naaz-Rokha partner joke: only `naazbt` (`bmf`, `fabrication`, `distant_suns` rewritten).
- (c) Silent vote + delegates reacting: none left. The chamber still appears in `future_sight`, `quash`, `zeal`
  and `laws_order`, each on a different act.
- (d) More zeal, cold military and dread: `versatile`, `greyfire`, `phoenixstandard`, `firmamentbt`,
  `obsidianbt`, `galvanize`, `munitions`, `mitosis`, `naalubt`, `muaatbt`, `blackops`.
- (e) Group-reaction closers replaced in `convoys`, `phoenixstandard`, `greyfire`, `versatile`.
- (f) American spelling: meters, colors, armor, favor, refueled, apologized, gray (scan of all 143 entries; the
  remaining regex hits are false positives such as "filled", "called").
- Nomad: singular "they" or no pronoun, as `factionLore.ts` does (`nomadbt` names the Nomad, `future_sight` has
  no pronoun).
- Whole-kind read after the fixes: longest run of "The ..." openings is 4 (abilities, promissory notes) and 2
  (breakthroughs). The audit file has a `## Final blind round` note and the regenerated verdict table.

### Blind round 3

Fresh sample, CHANGES_REQUESTED; last round, targeted fixes only (31 string values).

- Named entries: `antivirus` (no log; BIOMECHANICAL now only in `nekrobt`), `acq` (no "found ... already"),
  `devour` (no third "found"), `gashlai_physiology` (a helmsman steering into the supernova, no habit or wit
  tag), `yinbt` (ends on the dead man's rifle), `hacanbt` (a guild factor's line, no negation opener).
- Sources: Kenara and Harcarun (Hacan lore, `factionLore.ts` lines 639-655) and Salient Sun (line 1668) are
  sourced; nothing removed.
- (a) Interrupted-action hinges: 17 found across the scope, 14 rewritten. 3 remain: `ambush`, `orbital_drop`,
  `technological_singularity`. `future_sight` also lost the aurei pouch it shared with `riderm`.
- (b) "found ... already": only `raid_formation` (`acq` rewritten; `laws_order` and `versatile` lost their
  "already" consequence).
- (c) Openers: 15 moved from "The + noun + verb" to a line, a name or an object. "The ..." openings went from 59
  to 44 of 143; the longest run is 3.
- (d) Forms: signed quote `zeal`; overheard lines `analytical`, `miniaturization`, `ambuscade`, `scavenge`,
  `hacanbt`, `bastionbt`; these join the inscriptions in `nocturne`, `solbt` and `unrelenting`.
- (e) `survivalinstinct`: the polite closer is gone (a sensor officer's cold report).
- Residuals: "The ..." is still the most common opening (about 30%). `bmf`, `creuss_gate`, `reclamation` and
  `terragenesis` still use "found", but without the "already" consequence. Not re-reviewed blind.

### Calibration batch

| id | kind | verdict | reason |
|---|---|---|---|
| `imperia` | ability (Mahact) | kept | guide's own "current" example; motto with a threat in it |
| `brilliant` | ability (Jol-Nar) | kept | scene ending on Sucaban's line, which carries the joke |
| `devotion` | ability (Yin) | kept | a captain's last transmission to his brothers, close to the effect without paraphrasing it |
| `armada` | ability (Letnev) | rewritten | "where others see X, the Barony sees Y" contrast plus a faction summary -> Arc Prime berth register (log form) |
| `crafty` | ability (Yssaril) | rewritten | list of documents plus a faction-habit template -> a Guild archivist on Haarsath, overheard |
| `gashlai_physiology` | ability (Muaat) | rewritten | "Forged in the furnaces" faction summary -> a Fire Warden loosening his Ember suit inside the corona |
| `versatile` | ability (Sol) | rewritten | résumé that claims Sol "adapts faster than any rival" -> a Churchill Prima duty roster (field note, warmth) |
| `hubris` | ability (Mahact) | rewritten | narrator summary of Mahact pride -> golden emissary recording an alliance offer as a surrender (black political comedy) |
| `the_company` | ability (Nomad) | rewritten | fragment summary that also contradicted the faction lore ("face none of them have ever seen") -> Mercer and Artuno at the Sumerian briefing table |
| `l1z1xbt` | breakthrough (L1Z1X) | kept | guide example; one exact physical event |
| `titansbt` | breakthrough (Titans) | kept | one strange fact, short |
| `keleresbt` | breakthrough (Keleres) | rewritten | construction list plus setting sentence -> first relay at Custodia Vigilia picking up three neighbours at once |
| `firmamentbt` | breakthrough (Firmament) | rewritten | row of fragments plus "already set the pieces" closer -> Sharsiss's untouched ledger, dread ending on "For afterwards." |
| `naazbt` | breakthrough (Naaz-Rokha) | rewritten | "like a single pilot" simile, second sentence explains the first -> four Eidolons merging, with Dart and Tai still arguing inside |
| `xxchabt` | breakthrough (Xxcha) | rewritten | moral closer ("who stood beside us when the sky darkened") -> gerr root pipe and a place in the King's gardens paid instead of ore; does not reuse the guide's model |
| `sever` | PN (Crimson) | kept | guide-praised; one-line in medias res |
| `greyfire` | PN (Yin) | kept | borderline: opens on a noun-phrase fragment, but "get up again wearing Darien's white" carries it; the blind round should test it |
| `fires` | PN (Muaat) | rewritten | long two-scene note the ticket named -> Fire Warden handing over war sun plans with a jab at the Jol-Nar |
| `ms` | PN (Sol) | rewritten | near-copy of `orbital_drop` -> the giver's line at the handover (Sol attache, House of the People) |
| `scepter` | PN (Mahact) | rewritten | "Forged in gold..." dossier -> in medias res: three admirals turning toward one empty system |

Facts used, all from `factionLore.ts` or `assets/data/**`: Arc Prime; Haarsath, Shalloq, the Lazax leaving
(Yssaril); Fire Warden, Ember suit, Jol-Nar war sun history (Muaat); Churchill Prima, Jord, House of the People
(Sol); golden emissaries, surrender as slavery (Mahact); Sumerian Station, Field Marshal Mercer, Artuno the
Betrayer (Nomad, `leaders/pok.json`); Custodia Vigilia (`breakthroughs/te_breakthroughs.json`); Sharsiss, cadre
leaders, election on Cronos (Firmament); Eidolon, Dart and Tai (Naaz); gerr root pipes, King's gardens, Letnev
history (Xxcha).

### Edited_published (listed, not rewritten)

All 7 in-scope `ours` leaders are `edited_published`, so none were touched: `sardakkcommander`,
`keleresheroharka`, `hacanhero`, `keleresherokuuasi`, `keleresheroodlynn`, `jolnarhero`, `argentagent`. The
ability, breakthrough and promissory-note kinds have no `edited_published` entries.

### QA

Final run after the full pass:

- `uv run python scripts/lore_provenance.py`: output identical to the run before any edit (diffed with
  `Compare-Object`). cardLore leader 90/0/7, promissoryNote 0/0/49, breakthrough 0/0/31, ability 0/0/73.
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/entities/lore`: no issues.
- `npx vitest --run src/entities/lore`: 6 files, 36 tests passed.
- Anti-vacuity: not applicable. This is a copy change with no new behaviour; the existing lore tests guard the
  structure.

### Notes

- The 10 `bsp_*_alliance` notes stay out of scope (orchestrator ruling: they repeat the BSP commander text).
- `galvanize` and `ragh` also exist in other kinds (lines 252 and 1393). Every edit matched on id plus trailing
  comment, and those two lines are unchanged.
- About 36% of the entries still open on "The ...". The printed leaders do the same; no run of more than four
  remains in any kind.
- For the final blind round: 49 entries were kept without rewriting (list in the audit file), including the
  guide-praised ones and `foresight`, `future_sight`, `pillage`, `orbital_drop`, `stall_tactics`.
