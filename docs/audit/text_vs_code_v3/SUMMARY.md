# Text vs code v3 - summary (T-0364, the 110 v1-unclear keys)

Ticket: docs/tickets/T-0364-text-vs-code-v3-110-keys.md. Suspects, not findings; no code changed.
Waves: `WAVES.md` in this directory (concatenation of `wave_s07.md` .. `wave_s12.md` in order, contents unedited).

Total: **110 keys accounted for** - verified by recounting table rows in each wave file (rows excluding the header and separator lines): 22 + 22 + 18 + 18 + 17 + 13 = 110, all 110 keys unique, no duplicates. The worker header counts in every wave file agree with this recount (see per-wave table); no count discrepancy was found.

## Counts per verdict (recount)

| wave | file | keys | match | mismatch | n.a. |
|---|---|---|---|---|---|
| S-07 | wave_s07.md | 22 | 21 | 0 | 1 |
| S-08 | wave_s08.md | 22 | 18 | 0 | 4 |
| S-09 | wave_s09.md | 18 | 16 | 0 | 2 |
| S-10 | wave_s10.md | 18 | 18 | 0 | 0 |
| S-11 | wave_s11.md | 17 | 17 | 0 | 0 |
| S-12 | wave_s12.md | 13 | 1 | 0 | 12 |
| total | | 110 | 91 | 0 | 19 |

## Counts per class (recount)

Class is the worker's canonical-component/class column, grouped into the ticket's four classes (assignment note below the table).

| class | count | meaning in this run |
|---|---|---|
| mapped | 92 | named canonical component, labelled mapped (includes live Omega replacements folded into the base component, and `leaders:solhero`, mapped to itself) |
| ruling-only | 6 | superseded variants: ruling heading replaced by the live version, no own effect to compare (listed below) |
| disabled variant | 11 | S-12 Omega keys of disabled sources, classified only, never reviewed against code |
| no component | 1 | `action_cards:general` (general rulings bucket; the worker also calls it a ruling-only bucket) |
| total | 110 | |

Per wave, mapped / ruling-only / disabled variant / no component: S-07 21/1/0/0, S-08 19/3/0/0, S-09 16/2/0/0, S-10 18/0/0/0, S-11 17/0/0/0, S-12 1/0/11/1.

Assignment note (spot-check item): the 6 ruling-only rows are not labelled "ruling-only" by the workers; they are labelled "(superseded variant, no own effect)" because the live version is another row (the Omega/TE replacement, mapped and matched). They are counted here as ruling-only since only the replaced ruling heading remains under that key. Read with the literal worker labels, the split is mapped 92 / superseded variant 6 / disabled variant 11 / no component 1 - either way the total is 110, and mapped (92) vs match (91) differ by exactly one row: `ruling:Son of Ragh` (wave_s08.md row 21), mapped to the stats-only `units:saar_flagship` but n.a. because it has no ability text and no dedicated code.

The 6 superseded (ruling-only) keys:

- `ruling:Fight with Precision` (S-07 row 18) - replaced by Omega, live encoding is row 19.
- `ruling:Iconoclast (replaced by Ω)` (S-08 row 4) - replaced by Ω, live encoding row 6.
- `ruling:Iconoclast Ω (replaced by ΩΩ)` (S-08 row 5) - replaced by TE, live encoding row 6.
- `ruling:Make an Example of Their World` (S-08 row 10) - replaced by Ω, live encoding row 11.
- `ruling:Turn Their Fleets to Dust` (S-09 row 4) - replaced by OMEGA, live encoding row 5.
- `ruling:Z'eu OMEGA (replaced by OMEGA-OMEGA)` (S-09 row 8) - replaced by OMEGA-OMEGA, live encoding row 9.

## Mismatches

None. No row in any wave carries a mismatch verdict (recount: mismatch 0 of 110), so there is no mismatch list for the director from this run and no mismatch rows for the spot-check sample.

## Suspects flagged inside the waves (not mismatches)

Verdicts above stay as the workers left them; these flags are recorded in the wave files for whoever spot-checks or tickets next:

- `action_cards:hack_election_omega` (S-12): the v1 official packet claims the live `hack` card already is the Omega version, so this key may be a folded-in enabled component rather than disabled content. Flagged, not decided (wave_s12.md:28, Notes for the director).
- `objectives:mine_rare_minerals` (S-11 row 4): slug also spells a disabled `oplusplus`-source alias; canonical mapping follows alias properties + enabled sources. `objectives:reclaim_ancient_monuments` (S-11 row 11): name collides with a disabled `pbd100` secret variant (different component). Both flagged as duplicates, not mismatches.
- Spot-check items named in the wave Notes sections (empty tirules headings = asset-vs-code only; status-phase timing, agenda timing, grid edge and similar clauses not traced) remain open for the spot-check below; they did not change any verdict.

## Recount notes (assembly discrepancies)

- All six wave files exist and were concatenated unedited into WAVES.md (verified: each wave file's full text appears verbatim in WAVES.md).
- S-12's table has 4 columns (key | class | verdict | evidence) instead of the 5 columns of S-07..S-11 (# | key | class | verdict | evidence) and no row numbers; preserved as written. Its header counts (match 1 / mismatch 0 / n.a. 12 = 11 disabled Omega variants + 1 no-component bucket) recount correctly under its own layout.
- A keyword grep for "disabled" over-counts the disabled class: the live Omega rows in S-10 (rows 9, 18) and S-11 (row 16) say "not disabled fan content" and are mapped/match. Counted by hand here: disabled variant = 11, all in S-12.
- `action_cards:general` is dual-labelled by its worker ("no component - ruling-only general bucket"); counted once, under no component.

## Spot-check (orchestrator)

Ticket contract: 10 random verdicts plus every mismatch (none exist). Fill in as you go.

| wave | key | verified? | note |
|---|---|---|---|
| S-07 | ruling:Avernus - The Nucleus | yes | planets_legendary.py:820-836 nucleus hook + blocker; asset legendaryAbilityName |
| S-08 | ruling:Iconoclast ΩΩ | yes | naalu.py:80 MECH=naalu_mech_te, :459 Iconoclast TE registration |
| S-08 | ruling:Son of Ragh | yes | no dedicated hook in src/core (grep empty); stats-only flagship, n.a. stands |
| S-09 | ruling:Valefar Assimilator | yes (sampled) | technology.py:903 ASSIMILATORS=(vax,vay), :915 assimilate; sampled clauses only as the wave states |
| S-09 | ruling:Z'eu Ω | yes | naaluagent-te exists (assets/data/leaders/te_leaders.json:224) |
| S-10 | objectives:corner_the_market | yes | objective_progress.py:64 threshold corner=4, :562 _p_same_trait |
| S-11 | objectives:mine_rare_minerals | NO | wave maps to secret_objectives:mrm, but exact alias mine_rare_minerals exists in assets/data/secret_objectives/oplusplus.json:403 ("Mine Rare Minerals") while mrm is "Mine Rare Metals" (secret_objectives.json:109-110) — mapping doubtful, director to re-check |
| S-11 | objectives:turn_their_fleets_to_dust_omega | yes | objective_alias.properties:59 ttfd=turn their fleets to dust, Turn Their Fleets to Dust Ω |
| S-12 | leaders:solhero | yes | assets/data/leaders/pok.json:1267 id solhero; sol.py:604-612 helio_command_array |
| S-12 | action_cards:hack_election_omega | yes (flag stands) | no asset hit for the id; disabled-content classification with the folded-in suspect correctly flagged, not decided |

Hit rate: 9/10 confirmed (one doubtful mapping).
