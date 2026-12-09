---
id: T-0261
title: Compliance audit counts only components a faction or deck actually uses
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

The night audit (T-0254) listed 29 official components as "broken", and the user's review showed none of them
is a real gap: they are old versions nobody uses, another game mode, a homebrew entry with a wrong source, or a
data duplicate of a working card. The audit must answer "what in the game I play does not work", so it must
start from what the factions in play and the decks actually use, and list the rest separately.

## Context

- Tool: `src/audit/compliance_sweep.py`, `tests/test_compliance_sweep.py` (T-0254, status `review`, uncommitted -
  build on it), reports `docs/audit/2026-12-09/COMPLIANCE_OFFICIAL.md` / `COMPLIANCE_PAX.md`.
- What the user's review found (2026-12-09): `naalu_mech`, `naalu_mech_omega`, `naaluagent` are not in the Naalu
  faction lists (it uses `naalu_mech_te`, `naaluagent-te`); `orlandohero` is not Bastion's hero (`bastionhero`);
  `nekroc4r` / `nekroc4y` are not Nekro faction techs (`vax`, `vay`); `promissory_notes:rider` is not a Keleres
  note (`riderm` / `riderx` / `ridera`); `border_anomalies:void_tether` is the token of the working Empyrean
  breakthrough `breakthroughs:empyreanbt` (`src/core/hooks/factions/empyrean.py:89`, `:934-1001`), not a card.
- Faction lists: `assets/data/factions/*.json` (`units`, `factionTech`, `leaders`, `promissoryNotes`,
  `abilities`, breakthroughs) through the registry - never parse JSON by hand if the registry exposes it.
- T-0260 (in parallel) adds `assets/excluded_components.json`, read by the catalog. Do not edit that file or the
  registry; once it lands, excluded entries simply vanish from the catalog. Mention excluded ids in the report
  header if the file exists.

## Steps

1. `src/audit/compliance_sweep.py` - per content set, compute the reachable universe: every component referenced
   by a faction of that set (all variants), every card of that set's decks, generic/rule components (abilities,
   agendas, objectives, relics, explores, legendary planets, generic cards). Severity buckets apply only to
   reachable components.
2. Unreachable catalog entries go to a new section "Not used by any faction or deck (N)", each with the reason
   detected: replaced by `<id>` (a faction uses a newer entry of the same base type/name), homebrew source, or
   no reference. They never count as broken.
3. Token duplicates: a catalog entry that is the token/marker of another component (match by name across
   categories, e.g. `void_tether` <-> `empyreanbt`) is reported under that component, not as broken. Derive the
   link from data, no hardcoded id pairs.
4. `tests/test_compliance_sweep.py` - the Naalu/Bastion/Nekro/Keleres examples above are not broken and appear
   in the unused section with the right reason; `void_tether` is linked to `empyreanbt`; a faction-referenced
   component without an effect is still broken (pick one from the output, not from memory).
5. Regenerate both reports.

## Done when

- `uv run python -m src.audit.compliance_sweep --write` regenerates both reports with the new section.
- No component from the user's review list is `broken`.
- The remaining `broken` rows are each a component that some faction or deck of that set really uses.

## QA

```bash
uv run pytest -q tests/test_compliance_sweep.py
uv run ruff check src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run mypy src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run python -m src.audit.compliance_sweep --write
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- `src/core`, `src/api`, `src/engine`, `assets/**` (T-0260, T-0262 own data changes).
- Other `src/audit` modules (reuse, do not change).
- Trailer files of the paused parallel session.

## Result

### What changed

- `src/audit/compliance_sweep.py`
  - new `reachable_universe(registry)` (T-0261 Step 1), all edges read from the registry:
    every `FactionDef` list (units, leaders, faction/starting technologies, promissory notes,
    abilities) plus the faction's breakthrough; every card of the action-card and technology
    decks through `variants.game_deck_ids`; the generic/rule components (abilities, agendas,
    public/secret objectives, relics, exploration cards, legendary planets, generic cards); the
    unit card behind an upgrade technology in use (`UnitDef.required_tech_id`); the attachment
    every exploration card places (`ExplorationDef.attachment_id`).
  - new severities `not-used` and `token-of`; severity buckets are now computed only for rows in
    the universe. An entry outside it gets its reason from data: `replaced by <id>` (same
    category, equal name or shared identifying word; leaders also by faction + type), `token or
    marker of <id>` (board object with the name of a used component in another category), the
    homebrew branch (entry faction absent from the faction data), or "no reference".
  - `Row.duplicate_of`, `Sweep.reachable`, `Sweep.exclusions` (the registry's own
    `component_loader.Exclusion` tuple - the audit never parses the JSON itself), report header
    (universe rule, universe counts, the exclusion count + ids from the registry), a
    `## Token or marker of another component` section grouped under the component it belongs
    to, and `## Not used by any faction or deck`; section order Broken -> … -> Token ->
    Not used -> Untested.
- `tests/test_compliance_sweep.py` - 35 tests. New: universe edges, only the universe has
  severity buckets, review examples never broken, unused reasons from data, token link derived
  from the name (synthetic components), `void_tether` -> `empyreanbt`, report section order,
  report header lists the exclusions, faction-referenced broken example picked from the output.
  Updated: the hardcoded `age_commerce`/`iihq` example is gone (the run picks its own broken
  row); `naaz_voltron` (now outside the universe) replaced by `cabal_spacedock2` in the via-unit
  list; the category set tolerates the T-0260 exclusion of `galactic_events`.
- `docs/audit/2026-12-09/COMPLIANCE_OFFICIAL.md`, `COMPLIANCE_PAX.md` - regenerated.

### QA

```text
uv run pytest -q tests/test_compliance_sweep.py      -> 35 passed
uv run ruff check src/audit/compliance_sweep.py tests/test_compliance_sweep.py -> No issues found
uv run mypy src/audit/compliance_sweep.py tests/test_compliance_sweep.py       -> No issues found
uv run python -m src.audit.compliance_sweep --write  -> wrote both reports
uv run pytest -q tests/test_tickets.py               -> 6 passed
```

Skipped: none of the ticket's QA. Not run: the full suite (out of scope for this ticket).

### New counts

- Official: **broken 0** (was 29), not-used 25, token-of 2, total 870. Every row that used to be
  a false positive is either outside the universe, a token/marker, or excluded (T-0260).
- PAX: **broken 3**, not-used 25, token-of 3, total 887. Broken and all faction-referenced:
  `leaders:xxchaagent`, `promissory_notes:fires`, `promissory_notes:gift` (`iihq` is now
  excluded and gone from both sets).
- `void_tether` is `token-of` under `breakthroughs:empyreanbt`; `titanspn` under
  `promissory_notes:terraform`; PAX `attachments:nanoforge` under `relics:nanoforge`.
- The report header shows the exclusion count and ids (`galactic_events:*`, `naaluagent`,
  `orlandohero`, `rider`, `iihq`, `nekroc4r`, `nekroc4y`, `naalu_mech`, `naalu_mech_omega`),
  read from `registry.exclusions`; those ids are absent from the catalog, so the tests skip them
  and still assert the rule on the entries that remain.

### Anti-vacuity

Temporarily disabled the reachability branch in `collect` (`if False and component.key not in
universe:`), same session, same test file:

```text
FAILED test_broken_rows_are_specific[official|pax-1.0]
FAILED test_only_the_universe_has_severity_buckets[official|pax-1.0]
FAILED test_review_examples_are_not_broken[official|pax-1.0]
FAILED test_unused_entries_carry_a_reason_from_the_data
       AssertionError: ('border_anomalies:void_tether', 'broken')
FAILED test_token_duplicate_is_reported_under_its_component
       AssertionError: assert 'broken' == 'token-of'
FAILED test_report_has_the_unused_and_token_sections
       AssertionError: '`mentak_cruiser3`' in '## Not used ... (0)'
9 failed, 26 passed
```

Restored the branch and re-ran: `35 passed`. The reachability branch is therefore what these
tests measure; they do not pass without it.

The header change was proven the same way: with the `if excluded:` block disabled,
`test_report_header_lists_the_exclusions` fails at `assert '**9** entries' in head`; restored,
the file is green.

### Notes / open questions

- The `homebrew entry` branch is implemented but no current entry triggers it: T-0262 removed
  the mislabelled `ghemina_carrier2` from the catalog. It stays as the documented third reason
  and is unit-tested only indirectly (no synthetic entry can inject a faction into the registry
  without touching `src/core`).
- `technologies:iihq` is now excluded by `assets/excluded_components.json` (T-0260), so the
  official set has no broken row at all; the next time a reachable component loses its effect
  the sweep reports it again without a code change.
- The report records each guard's own verdict; at generation time all four guards and the data
  audit pass.

