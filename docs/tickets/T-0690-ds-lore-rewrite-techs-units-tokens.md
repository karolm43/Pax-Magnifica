---
id: T-0690
title: Discordant Stars technology, unit, token and attachment lore rewritten from scratch (Opus + humanizer)
status: done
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

## Result

### Calibration batch

Run 1 (2026-12-18), calibration only per LORE_STYLE.md §7: 20 entries in
`frontend/src/entities/lore/dsCardLore.ts`, string values only, 17 factions, four kinds. Facts from the DS assets
(`technologies/ds.json`, `units/ds.json`, `abilities/ds.json`, `attachments/ds.json`) and `dsFactionLore.ts`;
no new named people, worlds or institutions. The T-0689 carried-over entries are untouched (later batch).

- technology: `dsceldsd` (Celdauri), `dsdihmy` (Dih-Mohn), `dsvaylcr` (Vaylerian), `dszelir` (Zelian),
  `dsnokay` (Nokar), `dskolly` (Kollecc)
- unit: `axis_flagship` (Axis), `cheiran_mech` (Cheiran), `edyn_mech` (Edyn), `nivyn_mech` (Nivyn),
  `florzen_fighter` (Florzen), `veldyr_flagship` (Veldyr), `lanefir_mech` (Lanefir), `kortali_flagship` (Kortali),
  `rohdhna_mech` (Roh'Dhna, log form)
- feature: `glory` (Kjalengard), `wound` (Nivyn)
- attachment: `veldyrtaxhaven` (Veldyr), `lizhotrap1` (Li-Zho), `gledgebase` (Gledge)

Registers spread on purpose: military cold (`dsvaylcr`, `dsdihmy`, `veldyr_flagship`, `cheiran_mech`), dread
(`dszelir`, `nivyn_mech`, `wound`, `edyn_mech`, `rohdhna_mech`), zeal / ritual (`kortali_flagship`,
`axis_flagship`, `lanefir_mech`), honour / warmth (`glory`, `gledgebase`), merchant or dry wit (`dsceldsd`,
`dsnokay`, `dskolly`, `veldyrtaxhaven`, `lizhotrap1`), tension (`florzen_fighter`). Checked against the T-0688 /
T-0689 entries of the same factions to avoid repeated images (Moult split-shell, Axis "clicked" / invoice,
Nokar machine-shop moon, Veldyr brass plaque, Gledge singing crews, Li-Zho lacquered disc, Zelian capitals).
Avoided the quote -> role tag -> quote shape flagged in T-0689.

QA (frontend): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/entities/lore` exit 0;
`npx vitest --run src/entities/lore` 6 files / 36 tests passed. Diff: 20 lines changed in `dsCardLore.ts`.
Remaining entries, the carried-over T-0689 fixes, the whole-file read and the audit file wait for the blind-review
notes.

### Calibration notes (blind round)

15/20 clean. Flagged and rewritten: `glory` (lifted the §4 model -> now an inscription), `axis_flagship`
(setting opener, prayer metaphor -> one moment of welders on the enemy hull), `wound` (nothing to picture -> the
Wound towed into place), `dsceldsd` (three mechanics -> stops at "The refit had lowered the angle"), `edyn_mech`
(fragment row -> rebuilt middle, navigator image kept). Varied off habit + dry closer: `lanefir_mech`,
`veldyrtaxhaven`, `cheiran_mech`. Set-level rules applied to the rest: no habit + dry closer, no §4 model nouns,
more speech-first openings, overheard lines, mottos/inscriptions, signed quotes and logs; one mechanic per entry.

### Batches (run 2, 2026-12-18)

1. Augers, Axis, Bentor, Celdauri (19, incl. `axis_flagship`, `dsceldsd`)
2. Cheiran, Cymiae, Dih-Mohn, Edyn, `sigil`, `cheiranbt` (21)
3. Florzen, Free Systems, Ghemina, Ghoti (19, + `cymiae_mech` opener fix)
4. Gledge, Khrask, Kjalengard, Kollecc (22, incl. `glory`, `gledge_core`, `gledgebase`)
5. Kolume, Kortali, Kyro, Lanefir (16)
6. Li-Zho, Mirveda, Mortheus, Myko-Mentori + five opener fixes from the map read (31)
7. Nivyn, Nokar, Olradin, Roh'Dhna (22, incl. `wound`)
8. Tnelis, Vaden, Vaylerian, Veldyr, Zealots, Zelian + T-0689 carry-overs and the ability / promissory
   whole-file fixes (49)
9. Whole-file read fixes: 5 repeated openers in the new maps, `dspnveld1` (6)

All 182 entries in `technology` / `unit` / `feature` / `attachment` differ from HEAD. Whole-file read of all maps
(leaders included) done; `Bayari` 0 hits. Audit: `docs/audit/2026-12-17/lore/T-0690.md`.

Changed files: `frontend/src/entities/lore/dsCardLore.ts` (203 +/203 -, string values only),
`docs/audit/2026-12-17/lore/T-0690.md` (new), this ticket.

QA (run 2): `npx tsc --noEmit -p tsconfig.app.json` exit 0 (no errors); `npx eslint src/entities/lore` exit 0;
`npx vitest --run src/entities/lore` 6 files / 36 tests passed; `uv run pytest -q tests/test_tickets.py` 6 passed.
Anti-vacuity: not applicable (lore text only, no behaviour change). Skipped: backend QA (frontend string-only change).
Open: the reviewer's blind sample of the full set.

### Final blind round

Opus blind sample (30 entries, 20 ours). Fixed in `frontend/src/entities/lore/dsCardLore.ts`, string values
only, 23 entries; details in `docs/audit/2026-12-17/lore/T-0690.md` ("Final blind round").

- Rewritten as flagged: `kortali_flagship`, `wound`, `mykomentori_flagship`, `dsvadeb` (different scene and
  register from `axisbt`).
- Money closers cut from 14 of ~26 entries (`dsvadeb`, `axisbt`, `dspnveld1`, `dspnnoka`, `dspnrohd`, `dsceldr`,
  `nokar_mech`, `dsnokay`, `cloaked_fleets`, `dspnkoll`, `hired_guns`, `kyrohero`, `nokarbt`, `tneliscommander`)
  plus `celdauri_spacedock`; registers moved to cold, dread, honour and warmth. Kept where money is the faction
  voice (Vaden, Veldyr, Kollecc/Bentor).
- Flagship-as-body kept only in `cheiranbt`; `kollecc_flagship` (also the `decoy` echo) and `khrask_flagship`
  rewritten. Narrator "tenderly" / "gently" removed. `augers_mech` made concrete. `dskhrag` closer no longer
  repeats `garden_worlds`.

QA (frontend, 2026-12-18): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/entities/lore`
exit 0; `npx vitest --run src/entities/lore` 6 files / 36 tests passed. Skipped: backend QA (string-only
frontend change).

Rework check (Opus #high, 2026-12-18): VERDICT APPROVE on the 23 entries. Minor residuals: `kortali_flagship`
(what the gun crew volunteered for is implicit), `nokar_mech` (near-triad ending; shares the "When ... under fire"
shape with `mykomentori_flagship`). Orchestrator QA re-run: tsc 0 errors, eslint clean, lore vitest 36 passed.
