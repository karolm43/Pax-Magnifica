# Wave 3 (T-0342): PAX ruling `todo` partition — read-only report

- HEAD: `0f95b307` (`git rev-parse --short HEAD`, 2026-12-12). The working tree was dirty with
  parallel-session work (T-0312 chain); all counts below were recomputed on the tree as found, and
  the coverage guard is green on that tree, so the counts are internally consistent for it.
- Definition used (per ticket): an in-force point (class `[A]`/`[B]`/`[C]`/`[U]`) with status
  `todo` in `tests/pax_rulings_status.json` and no `@pax_ruling` citation
  (`tests/test_pax_ruling_coverage.py:28-32`).
- QA run for this wave: `uv run pytest -q tests/test_pax_ruling_coverage.py` — **5 passed**.
  Counts recomputed with `parse_corpus()` + `marked_ids()` from the same module. No other tests run.

## Recomputed totals (do not trust the ticket's starting numbers blindly)

| Quantity | Ticket Context (starting evidence) | Recomputed here |
|---|---|---|
| In-force points | 1,123 | **1,123** (1,124 parsed incl. 1 proposed `[C?]`) |
| Marked `@pax_ruling` (distinct) | 61 | **62** (114 citations) |
| `covered-by-flow` status entries | 26 | **26** (22 of them also `@pax_ruling`-marked; only 4 are status-only) |
| Distinct already-proven points | — | **66** (62 marked + 4 status-only covered-by-flow) |
| `todo` entries | 1,057 | **1,057** (classes: A 498, C 493, U 39, B 27) |
| In-force points with neither mark nor status | 1 (`C_action_cards/ghost-squad/9`) | **0** |

`C_action_cards/ghost-squad/9` is now cited by
`tests/test_pax_action_cards.py::test_ghost_squad_pax_reacts_to_own_commit` and maps to **T-0313
(done)** — `docs/tickets/T-0313-pax-ghost-squad-any-player-commit.md:61-65,77`. The ticket Context
sentence "exactly 1 with neither" is stale at this HEAD; do not re-ticket it. The other 8 Ghost
Squad points (1–8) are still `todo`; points 5/7/8 are in fact exercised by existing tests (see
bonus verifications below).

## Classes

- **(a) Already proven under another name** — a named test (PAX content set) whose body asserts the
  point's claim. Verified by reading test bodies, not by name match. Sub-label **(aO)** = proven
  only in the official content set for the official card/same machinery; the PAX-set behaviour is
  then unproven and counted under (b), but the missing step is a PAX rerun/citation, not a new test.
- **(b) Truly needs a test** — no test body found that asserts the claim (in the PAX set). Partial
  coverage (some clauses asserted) counts as (b).
- **(c) Blocked by an open ⚠ ASSUMPTION** — the point *is* the assumption (census below). Counted
  strictly by point, not by neighbouring section.

### Sampling method (for the extrapolated (a) estimate)

Deterministic stratified sample: per `docs/rules_pax/` file, every ⌊n/6⌋-th `todo` point in file
order, 6 per file (fewer only if the file is smaller) — **66 of 1,057 points**. Candidates were
found by heading-keyword search over `tests/**/test_*.py`, then every candidate claimed as (aP) was
body-checked by reading the test. **Verified count = 10 sample points (aP) + 2 bonus points**
(body-checked while reading the Ghost Squad section, outside the stride sample) = **12**.
The extrapolated estimate applies the per-file sample rate (aP/6) to the file's `todo` count; with
n=6 per file these are indicative only (a 0/6 file can still hide a substantial proven minority).
The bonus verifications show the stride sample *understates* at least C_action_cards.

### Per-file partition

| File | todo | (a) verified (sample + bonus) | (a) estimated (sample rate) | (c) blocked | (b) needs test (est.) |
|---|---|---|---|---|---|
| C_action_cards.md | 44 | 2 + 2 bonus = 4 | ≈15 | 0 | ≈29 |
| C_agendas.md | 214 | 1 | ≈36 | **3** | ≈175 |
| C_exploration_cards.md | 16 | 0 | ≈0 | 0 | 16 |
| C_leaders.md | 93 | 0 | ≈0 | 0* | 93 |
| C_objectives.md | 105 | 1 | ≈18 | 0 | ≈87 |
| C_promissory_notes.md | 103 | 2 | ≈34 | 0 | ≈69 |
| C_relics.md | 131 | 3 | ≈66 | 0 | ≈65 |
| C_technology.md | 179 | 0 | ≈0 | 0* | 179 |
| C_units.md | 79 | 1 | ≈13 | 0 | ≈66 |
| F_firmament.md | 74 | 0 | ≈0 | 0* | 74 |
| R_absol_rules.md | 19 | 0 | ≈0 | 0 | 19 |
| **Total** | **1,057** | **12 verified** | **≈182** | **3** | **≈872** |

\* See (c) census: two ⚠ bullets in these files block no existing `todo` point ID.

Sample detail (file, sample aP of 6): C_action_cards 2 (aP: `action-cards/1`, `hack-election/2`;
b: `confusing-legal-text/2` timing clause unasserted, `direct-hit/1` + `ghost-squad/3` official-only,
`salvage/2` no body found), C_agendas 1 (aP: `minister-of-antiquities/2`; aO→b:
`agendas/1` abstaining, `classified-document-leaks/2`, `enforced-travel-ban/1` Creuss exemption;
b: `nexus-sovereignty/3`, `shared-research/2` frontier-token clause), C_exploration_cards 0 (aO→b:
`abandoned-warehouses/1` commodity cap, `demilitarized-zone/2`; b: `exploration-cards/1`,
`abandoned-warehouses/3`, `demilitarized-zone/4`, `demilitarized-zone/6`), C_leaders 0 (b:
`leaders/1`, `claire-gibson/4`, `rear-admiral-farran/1`, `emissary-taivra/2`, `suffi-an/4` partial,
`magmus/5`), C_objectives 1 (aP: `populate-the-outer-rim/3`; b: `objectives/1`,
`become-the-gatekeeper/3`, `dictate-policy/3`, `foster-cohesion/4`,
`learn-the-secrets-of-the-cosmos/4` — decorated `@ruling` in the official corpus but the body never
asserts anomaly distinctness), C_promissory_notes 2 (aP: `antivirus/5`, `promise-of-protection/4`;
b: `promissory-notes/1`, `support-for-the-throne/1`, `malevolency/2` partial, `tekklar-legion/1`),
C_relics 3 (aP: `luxarch-treatise/2`, `scepter-of-emelpar/4`, `the-crown-of-emphidia/4`; b:
`relics/1`, `plenary-orbital/6`, `tyrant-s-lament/4` partial), C_technology 0 (partial aP→b:
`sarween-tools/4`, `space-dock-ii/3`, `spatial-conduit-cylinders/2`; aO→b: `predictive-intelligence/1`;
b: `technologies/1`, `prototype-war-sun-ii/2`), C_units 1 (aP: `moyin-s-ashes/6`; b: `units/1`,
`space-dock-ii/3`, `super-dreadnought-ii/1` aO, `prototype-war-sun-ii/5` partial,
`letani-behemoth/5` partial — pickup refused, route-preview/retreat clauses unasserted),
F_firmament 0 (b: `plot-cards/1`, `siphon/2` partial, `o-plots-within-plots/3`, `x-malevolency/1`
partial, `x-planesplitter/6`, `o-sharsiss-the-blade-beckons/1`), R_absol_rules 0 (aO→b:
`8-agenda-phase/2`; b: `3-action-phase/1`, `8-agenda-phase/5`, `8-agenda-phase/8`,
`81-status-phase/1`, `agenda-phase/1`).

### Verified (a) citations (body-checked)

Sample (10): `C_action_cards/action-cards/1` →
`tests/test_pax_action_cards.py::test_pax_action_card_logic_is_registered_only_in_pax`;
`C_action_cards/hack-election/2` → `tests/test_pax_action_cards.py::test_pax_hack_election_swaps_votes`
(votes swap + outcome recomputed); `C_agendas/minister-of-antiquities/2` →
`tests/factions/test_flows_absol.py::test_minister_antiquities_in_the_incentive_program_window`
(relic taken and action cards still drawn); `C_objectives/populate-the-outer-rim/3` →
`tests/test_pax_objectives_public.py::test_outer_rim_counts_neutral_units_as_another_players`;
`C_promissory_notes/antivirus/5` → `tests/factions/test_flows_pax_notes.py::test_pax_antivirus_in_a_space_combat_round`
(note back immediately, ban placed); `C_promissory_notes/promise-of-protection/4` →
`tests/factions/test_flows_pax_notes.py::test_pax_promise_of_protection_takes_the_holders_ship_from_the_board`
(explicit ship named and removed); `C_relics/luxarch-treatise/2` →
`tests/test_pax_relics_b.py::test_luxarch_activation_returns_the_tactic_token_to_reinforcements`;
`C_relics/scepter-of-emelpar/4` → `tests/test_pax_tech_faction.py::test_scepter_of_emelpar_blocks_magmus`;
`C_relics/the-crown-of-emphidia/4` →
`tests/test_relics.py::test_pax_emphidia_offers_the_tomb_purge_at_the_start_of_the_status_phase`;
`C_units/moyin-s-ashes/6` → `tests/factions/test_flows_yin.py::test_pax_moyin_ashes_discount_and_deploy_options`
+ `::test_pax_moyin_ashes_replaces_a_mech_with_a_mech` (base discount and DEPLOY surcharge both −1).

Bonus (2, outside the stride): `C_action_cards/ghost-squad/7` →
`tests/test_pax_action_cards.py::test_ghost_squad_pax_needs_no_second_planet`;
`C_action_cards/ghost-squad/8` → `tests/test_pax_action_cards.py::test_ghost_squad_moves_from_several_planets`.

## (c) Blocked by an open ⚠ ASSUMPTION — census

Strictly blocked `todo` points (the point text *is* the assumption; a test would pin an undecided
user question). All three are in C_agendas, all class `[C]`, all currently `todo`:

1. `C_agendas/minister-of-policy/2` — `docs/rules_pax/C_agendas.md:389` (short-deck fallback draw).
2. `C_agendas/research-grant-reallocation/3` — `docs/rules_pax/C_agendas.md:545` (may research
   nothing; T-0197 open question).
3. `C_agendas/search-warrant/5` — `docs/rules_pax/C_agendas.md:560` (several token holders asked in
   initiative order from the speaker).

⚠ bullets that are **not** points and therefore block **0** `todo` IDs (counted in the table as 0,
listed here so the director does not double-count them in wave 4):

- `docs/rules_pax/C_leaders.md:393` — Sh'val two-defender choice (T-0202). No point covers the
  two-other-players case; the neighbouring points (`sh-val-harbinger/1,2,3,5`) are testable today.
- `docs/rules_pax/C_technology.md:225` — Integrated Economy ground-force placement planet choice.
  The adjacent point `integrated-economy/5` is already `covered-by-flow` (not `todo`); the
  assumption is a sub-clause of it, owned by wave 4.
- `docs/rules_pax/F_firmament.md:45` — `F_firmament/enervate/4`, class `[C?]`, **not in force**
  (the corpus's single proposed point), so not part of the 1,057. Also restated at
  `F_firmament.md:272` (Implementation gaps, no point).

Not counted in (c): the Magen Defense Grid owner-assign wording
(`C_technology/magen-defense-grid/1,3,4` are `todo`, `/2` is marked) — wave 4 owns that
contradiction; it carries no ⚠ marker, so it is not an assumption-blocked census item here.

## Proposed fix slices (one ticket each, owner = builder)

One `docs/rules_pax/` file per ticket, ≤40 `todo` points per slice, slices cut on heading groups in
file order. Each slice's job: add/verify tests in the named file, cite points with `@pax_ruling` (or
flip the status to `covered-by-flow` naming the test), and delete the consumed `todo` entries.
The 3 assumption-blocked points above stay `todo` and are **excluded** from the agendas slices that
contain them (slice sizes in brackets are after exclusion). Ghost Squad/9 is **not** in any slice
(T-0313 done).

| Slice | File / headings (todo pts) | Owns (test file) |
|---|---|---|
| W3-AC-1 | C_action_cards, `action-cards`…`salvage` (38) | `tests/test_pax_action_cards.py` |
| W3-AC-2 | C_action_cards, `tactical-bombardment` (6) | `tests/test_pax_action_cards.py` |
| W3-AG-1 | C_agendas, `agendas`…`clandestine-operations` (34) | `tests/test_pax_agendas_0.py` |
| W3-AG-2 | C_agendas, `classified-document-leaks`…`economic-equality` (36) | `tests/test_pax_agendas_1.py` |
| W3-AG-3 | C_agendas, `enforced-travel-ban`…`minister-of-commerce` (39; excl. `minister-of-policy/2`) | `tests/test_pax_agendas_2.py` |
| W3-AG-4 | C_agendas, `minister-of-exploration`…`prophecy-of-ixth` (39; excl. `research-grant-reallocation/3`) | `tests/test_pax_agendas_3.py` |
| W3-AG-5 | C_agendas, `public-execution`…`affirmation-of-divine-right` (38; excl. `search-warrant/5`) | `tests/test_pax_agendas_4.py` |
| W3-AG-6 | C_agendas, `discretionary-spending`…`term-limits` (25) | `tests/factions/test_flows_absol.py` |
| W3-EX-1 | C_exploration_cards, all headings (16) | `tests/test_pax_exploration.py` (new) |
| W3-LE-1 | C_leaders, `leaders`…`dirzuga-rophal` (40) | `tests/test_pax_leaders_a.py` |
| W3-LE-2 | C_leaders, `elder-qanoj`…`rickar-rickani` (38) | `tests/test_pax_leaders_b.py` |
| W3-LE-3 | C_leaders, `mathis-mathinus`…`trrakan-aun-zulok` (15) | `tests/test_pax_gate_leaders.py` |
| W3-OB-1 | C_objectives, `objectives`…`engineer-a-marvel` (40) | `tests/test_pax_objectives_public.py` |
| W3-OB-2 | C_objectives, `erect-a-monument`…`mechanize-the-military` (40) | `tests/test_pax_objectives_secret.py` |
| W3-OB-3 | C_objectives, `negotiate-trade-routes`…`unveil-flagship` (25) | `tests/test_pax_gate_objectives.py` |
| W3-PN-1 | C_promissory_notes, `promissory-notes`…`antivirus` (36) | `tests/test_pax_promissory_notes.py` |
| W3-PN-2 | C_promissory_notes, `creuss-iff`…`ragh-s-call` (38) | `tests/factions/test_flows_pax_notes.py` |
| W3-PN-3 | C_promissory_notes, `spy-net`…`war-funding` (29) | `tests/test_pax_gate_notes_relics_agendas.py` |
| W3-RE-1 | C_relics, `relics`…`nano-forge` (37) | `tests/test_pax_relics_a.py` |
| W3-RE-2 | C_relics, `plenary-orbital`…`stellar-converter` (40) | `tests/test_pax_relics_b.py` |
| W3-RE-3 | C_relics, `the-codex`…`the-syncretone` (25) | `tests/test_pax_relic_immunity.py` |
| W3-RE-4 | C_relics, `tyrant-s-lament`…`the-triad` (29) | `tests/test_relics.py` |
| W3-TE-1 | C_technology, `technologies`…`duranium-armor` (36) | `tests/test_pax_tech_generic_a.py` |
| W3-TE-2 | C_technology, `assault-cannon`…`integrated-economy` (36) | `tests/test_pax_tech_generic_b.py` |
| W3-TE-3 | C_technology, `fleet-logistics`…`4x41c-helios-v2` (37) | `tests/test_pax_tech_faction.py` |
| W3-TE-4 | C_technology, `super-dreadnought-ii`…`spatial-conduit-cylinders` (39) | `tests/factions/test_flows_pax_tech.py` |
| W3-TE-5 | C_technology, `lazax-gate-folding`…`archon-s-gift` (31) | `tests/test_pax_unit_upgrades.py` |
| W3-UN-1 | C_units, `units`…`advanced-carrier-ii` (35) | `tests/test_pax_unit_upgrades.py` |
| W3-UN-2 | C_units, `prototype-war-sun-ii`…`valkyrie-exoskeleton` (40) | `tests/test_pax_mechs_breakthroughs.py` |
| W3-UN-3 | C_units, `viper-ex-23`…`viper-hollow` (4) | `tests/test_pax_unit_upgrades.py` |
| W3-FI-1 | F_firmament, `plot-cards`…`o-neural-parasite` (40) | `tests/test_pax_gate_plots.py` |
| W3-FI-2 | F_firmament, `x-neural-parasite`…`x-the-reaping` (34) | `tests/test_pax_capture.py` |
| W3-AB-1 | R_absol_rules, all sections (19) | `tests/rulings_general/test_rulings_pax_absol_rules.py` (new) |

Sequencing notes for the director: W3-TE-5 and W3-UN-1/W3-UN-3 name the same test file
(`tests/test_pax_unit_upgrades.py`) — run them sequentially, not in parallel. The cheapest early
wins are the (aO) points (official-set proof exists; only a PAX-registry rerun/citation is missing)
and the ~182 estimated already-proven points, where a slice may mostly be citation work — but each
slice must still body-check before citing, as this wave's partial-coverage cases show.

## Caveats

- Extrapolation is from n=6/file; per-file (a) estimates are indicative, the verified 12 are not.
- "Proven" requires the test body to assert every clause of the point; several near-miss tests
  (official-set, partial clauses, adjacent claims) were deliberately counted under (b).
- Counts are for the dirty tree at HEAD `0f95b307`; if the parallel T-0312 work touches
  `tests/pax_rulings_status.json` or `@pax_ruling` citations before the director tickets these
  slices, re-run `uv run pytest -q tests/test_pax_ruling_coverage.py` and the recount first.
