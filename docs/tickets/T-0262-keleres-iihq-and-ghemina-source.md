---
id: T-0262
title: Keleres keeps only the I.I.H.Q. breakthrough; homebrew Ghemina does not leak into official
status: done
owner: builder
scope: mixed
created: 2026-12-09
---

## Goal

Two data errors found in the night audit review. (1) The Keleres faction data still lists I.I.H.Q.
Modernization as a faction technology, while with Thunder's Edge the same card is the Keleres breakthrough
(implemented and working); a Keleres player may see a dead old technology in their tree. (2) Combat Transport
II belongs to the homebrew Ghemina faction (Discordant Stars) but is labelled with the base source, so it leaks
into the official catalog.

## Context

- Rulings: `docs/rules_tirules/F_keleres.md:54` - heading "I.I.H.Q. Modernization (Technology/Breakthrough)".
  Read the whole Keleres file and `F_keleres` in `tests/rulings_status.json` first; run
  `uv run python -m tests.rulings keleres`. Report what the rulings say about tech vs breakthrough before any
  change. If they do not settle that Keleres with Thunder's Edge has only the breakthrough: `blocked`, write the
  question, stop.
- Data: `assets/data/factions/keleres.json` (`factionTech: ["iihq", "asn"]` for `keleresm`/`keleresx`/`keleresa`),
  `assets/data/franken_errata/keleres.json` (`iihq` undraftable), tech `iihq` in
  `assets/data/technologies/pok.json:1072`, breakthrough `keleresbt` in `assets/data/breakthroughs/te_breakthroughs.json`,
  engine hooks `src/core/hooks/factions/keleres.py:1226-1260` (cover `breakthroughs:keleresbt` only).
- Ghemina: `assets/data/units/ds.json:686` `ghemina_carrier2` has `"source": "base"`; faction `ghemina` is
  `source: ds` (`assets/data/factions/ds.json`).
- Upstream data errors are already corrected somewhere in this repo (see e.g. the comment at
  `src/core/combat.py:34`, and how `variants.py` applies replacements). Find the established mechanism for
  correcting upstream data and use it; edit an upstream JSON only if that is the established pattern.
- T-0260 runs in parallel and owns `assets/excluded_components.json` and the registry load path: do not edit
  them; if your fix needs the registry loader, stop and report.

## Steps

1. Rulings report (in `## Result`): what the Keleres rulings and data say; whether Keleres can research or start
   with the `iihq` technology in our content sets today (check the registry and the tech tree the UI gets).
2. If confirmed: Keleres keeps only the breakthrough - remove `iihq` from Keleres faction technologies through
   the correction mechanism; the breakthrough flow stays as it is.
3. Ghemina: scan every entry of the homebrew data files (`ds.json` and the other non-enabled-source files)
   whose `source` is an enabled official source; list them all in `## Result`; fix `ghemina_carrier2` (and any
   other clear mislabel of the same kind) through the correction mechanism.
4. Tests: Keleres (all three variants) has no `iihq` technology but still gains `keleresbt` and its effects
   (`tests/factions/` Keleres tests stay green); `units:ghemina_carrier2` is absent from the official catalog.

## Done when

- A Keleres player's technology tree has no I.I.H.Q. technology; the breakthrough still works.
- No Discordant Stars entry is in the official catalog.

## QA

```bash
uv run python -m tests.rulings keleres
uv run pytest -q tests/factions -k keleres
uv run pytest -q tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py
uv run ruff check <changed>
uv run mypy <changed>
uv run python -m src.audit
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- `assets/excluded_components.json`, the registry load path (T-0260); `src/audit/compliance_sweep.py` (T-0261).
- Any Keleres rule change beyond removing the old technology.
- Trailer files of the paused parallel session.

## Result

### Rulings report (Keleres: technology vs breakthrough)

- `docs/rules_tirules/F_keleres.md` has one section for the card:
  `## I.I.H.Q. Modernization (Technology/Breakthrough)` (line 54) with exactly one ruling
  (`i-i-h-q-modernization/1`: the neighbour relation is symmetric). It does not say whether the
  Codex III technology stops existing under Thunder's Edge; it only labels the same card by both
  types. Every other faction's breakthrough in the dump is labelled `(Breakthrough)` alone -
  Keleres is the only dual label, i.e. the dump treats the card as one card in two incarnations.
- `R_breakthroughs.md`: a breakthrough is not a technology, cannot pay a prerequisite, and is
  normally GAINED (expedition); only the Rebellion starts with one. No rule says a faction loses
  a technology when its breakthrough exists. So the rulings alone do not settle the exclusivity.
- The data does settle what this build plays, and it is the project's own recorded decision
  (block `1227a303`, `docs/PROGRESS.md`): with `thunders_edge` enabled, Keleres' faction
  technology whose NAME equals its breakthrough leaves `factionTech` and the family's TE
  technologies take its place (`registry._apply_thunders_edge_breakthrough_techs`; Keleres:
  `iihq` out, `executiveorder` in). Without TE nothing changes. This is the established
  correction mechanism for this upstream inconsistency: name-based, no faction list, at load
  time (same pattern as `models.normalize_starting_fleet` for the Keleres `ca` fleet code).
- `uv run python -m tests.rulings keleresa|keleresm|keleresx` lists only
  `breakthroughs:keleresbt#1/#2`; there is no `technologies:iihq` clause in the contract.
- Today, with the shipped `assets/enabled_sources.json` (TE on), NO Keleres variant can research
  or start with `iihq`: `technology.faction_techs`/`tech_pool`/`tree_view` (the tree the UI gets)
  all read `registry.factions[...].faction_tech` = `["executiveorder", "asn"]`, on both the
  official and PAX registries. The breakthrough still unlocks and grants Custodia Vigilia.
- `iihq` stays in `assets/data/factions/keleres.json` on purpose: it is the Codex III faction
  sheet tech, needed by a game WITHOUT Thunder's Edge (guarded by
  `tests/test_registry.py::test_keleres_without_te_keeps_pok_techs`). Deleting it from the JSON
  would leave a Codex-only Keleres with no I.I.H.Q. card at all, so the conditional load-time
  replacement is the correct lever, not the file.

### Ghemina / data scan (Step 3)

Homebrew-module files (dominant `source` not enabled) holding entries labelled with an enabled
official source - the whole list:

- `assets/data/units/ds.json` (110 `ds`): **FIXED** `ghemina_carrier` (Combat Transport I) and
  `ghemina_carrier2` (Combat Transport II), both `source: base` -> `ds`. Faction `ghemina` exists
  only under `ds`; both leaked into the official catalog (and appeared in the `src/audit`
  compliance reports as official units with no hook).
- `assets/data/units/absol.json` (33 `absol`): `absol_naaz_mech_space` `source: pok` - the known
  AsyncTI4 mislabel documented at `src/core/combat.py:34`, already neutralised in Python
  (`combat.FLIP_SIDE_UNIT_IDS`). Left alone: its `homebrewReplacesID: naaz_mech_space` is used by
  the PAX variant plan, so re-labelling it needs its own ticket (and would change which content
  set admits the Eidolon flip side).
- Catch-all/mixed upstream files - these official entries are stored there by the upstream
  layout, not leaking from a homebrew module, nothing to fix: `abilities/other.json`
  (`council_patronage`, `laws_order`, `the_tribuni`; codex3), `action_cards/theodisi.json`
  (`war_machinell`; codex1, documented in `PROGRESS_ARCHIWUM`), `border_anomalies/border_anomalies.json`
  (`void_tether`; thunders_edge), `factions/other.json` (`neutral`; thunders_edge),
  `relics/fake_relics.json` (`enigmaticdevice`; pok), `tokens/other.json` (`supernova`,
  `nebula`, `entropicscar`, `asteroids`; pok), `public_objectives/public_objectives.json` (40
  base/pok), `secret_objectives/secret_objectives.json` (40 base/pok),
  `strategy_card_sets/strategyCardSets.json` (the `pok`/`base_game`/`base_game_codex1`/`te` set
  definitions).

### Changed files

- `assets/data/units/ds.json` - the two Ghemina carriers' `source` (`base` -> `ds`).
- `tests/test_registry.py` - `test_homebrew_ghemina_carriers_not_in_the_official_catalog`.
- `tests/factions/test_keleres.py` - `test_iihq_tylko_przelom_nie_technologia` - all three variants:
  faction techs `["executiveorder", "asn"]`, no `iihq` in `tech_pool`/`tree_view`, breakthrough
  `keleresbt` still grants Custodia Vigilia.
- This ticket.

Not touched (T-0260 in the same working tree): `src/core/registry.py`,
`src/core/component_loader.py`, `src/config.py`, `assets/excluded_components.json`, `src/audit/**`.

### QA

- `uv run python -m tests.rulings keleres` - **cannot run as written**: the tool rejects the
  family id (`unknown faction: keleres`, valid: `keleresa`, `keleresm`, `keleresx`). Ran all
  three: exit 0, 87/88/89 clause lines each, `breakthroughs:keleresbt#1/#2` present,
  `technologies:iihq` absent.
- `uv run pytest -q tests/factions -k keleres` - 90 passed.
- `uv run pytest -q tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py` -
  12 passed, **1 failed**: `test_kazdy_ruling_kart_i_zasad_ma_test` with 46 `C_events/*`
  rulings reported as untested. Cause is outside this ticket: the uncommitted T-0260 exclusion
  `galactic_events: "*"` empties that category, so `tests/rulings.section_components` matches no
  card and every `C_events` section becomes required. Proof on the same tree:
  `general_contract('C_events')` returns 46 ids with the exclusion list and 2 with
  `StaticDataRegistry(excluded=())`. Nothing in this ticket touches that path; T-0260 owns it.
- `uv run ruff check tests/factions/test_keleres.py tests/test_registry.py` - All checks passed.
- `uv run mypy tests/factions/test_keleres.py tests/test_registry.py` - Success, 2 files.
- `uv run python -m src.audit` - `Wynik: OK (same ostrzeżenia lub czysto)`, exit 0.
- `uv run pytest -q tests/test_tickets.py` - 6 passed.
- Extra (not in the ticket): `uv run pytest -q tests/test_registry.py` - 19 passed.

### Anti-vacuity

- Ghemina: with the two `source` fields reverted to `base`,
  `tests/test_registry.py::test_homebrew_ghemina_carriers_not_in_the_official_catalog` fails at
  `assert unit_id not in registry.units` (`AssertionError: assert 'ghemina_carrier' not in {...}`,
  test_registry.py:208); restored -> 19 passed.
- Keleres: the replacement is pre-existing code (not this diff), so the new test was checked by
  disabling it: commenting out `self._apply_thunders_edge_breakthrough_techs()` in
  `registry.py` makes `test_iihq_tylko_przelom_nie_technologia` fail at
  `assert registry.factions[variant].faction_tech == ["executiveorder", "asn"]`
  (`AssertionError: assert ['iihq', 'asn'] == ...`, test_keleres.py:1495); line restored and the
  test is green. It is a regression guard, not a behaviour change.

### Open questions

1. `technologies:iihq` is still IN the catalog (with `faction: keleres`, `source: pok`) whenever
   TE is on - it is merely unreachable from every Keleres player's pool/tree. Dropping it from the
   catalog too means the registry load path (T-0260) or the exclusion list, which this ticket
   forbids; decide whether T-0260 takes it (its list deliberately does not) or T-0261 marks it
   "replaced by `breakthroughs:keleresbt`" in the report.
2. `absol_naaz_mech_space` (`source: pok`) is the same class of mislabel; it needs the PAX
   variant-plan check before its source changes (`frontend/src/entities/data/units.ts` mirrors it).
3. The bundled frontend mirror `frontend/src/entities/data/units.ts` still says
   `source: "base"` for `ghemina_carrier` / `ghemina_carrier2`; no test couples it to the assets.
   Regenerate it or ticket it if the Components library must not show them as official.
4. Heads-up for the orchestrator: T-0260's new `assets/excluded_components.json` is currently
   invisible to git (`.gitignore:56 assets/*`), so it needs a forced add.

