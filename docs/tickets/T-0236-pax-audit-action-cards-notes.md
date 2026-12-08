---
id: T-0236
title: PAX audit decisions - Construction Rider production, notes with no legal target, Bribery and Ragh's Call recorded
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game: a successful Construction Rider lets its player produce in the system of the placed space dock only
while they own the Minister of Industry law; a promissory note with no legal target cannot be played, for every
note (Political Favor without a space dock and a Trade Convoys reduction of 0 are refused). Bribery and Ragh's Call
keep today's behaviour, now recorded as user decisions with a test.

## Context

- User decisions: `docs/rules_pax/audit_2026-12-08/DECISIONS.md` K7, K8, K12/H33, K15 (+ L62 a, L64 b, L66 a, L72 b).
- Rulings report (2026-12-08, orchestrator session):
  - K7: point `docs/rules_pax/C_action_cards.md:62-63` (`construction-rider/4`, wrongly `[A]`), tirules
    `docs/rules_tirules/C_action_cards.md:65` ("while they own the Minister of Industry law ... use the PRODUCTION
    ability of their units in the system where they place their space dock; planets exhausted for it cannot be used
    to cast votes for the remainder of the agenda phase"). Today the clause is not implemented at all: the reward
    `src/core/hooks/reactions_agenda.py:1409-1429` (`_const_pax_reward`) only places the structure. Open a production
    grant (`state.production_grant`, see `src/core/agenda_phase.py:1510-1513`) only when a space dock was placed and
    the rider's player owns the Minister of Industry law (whichever variant is in play; ownership via the law
    registry, no hardcoded id beyond what the registry gives). Planets exhausted for it are barred from voting for
    the rest of the agenda phase - reuse an existing mechanism if one exists, otherwise stop and report.
  - K8: matches (`reactions_agenda.py:1099-1102, 1137-1138`). Add a PAX test: a player with 0 votes cast cannot
    play Bribery. Point `C_action_cards.md:32-33` (`bribery/2`) → `[U]`, text unchanged.
  - K12: matches (`src/core/hooks/promissory_pax.py:991-993`). Add a test: a planet the Saar player controlled before
    the gain does not trigger Ragh's Call. Point `docs/rules_pax/C_promissory_notes.md:217-218` (`ragh-s-call/1`)
    → `[U]`, text unchanged.
  - K15: generic input guard `src/core/promissory_play.py:469-472`. Gaps: Political Favor `_favor_condition`
    (`promissory_pax.py:669-679`) does not check `_dock_systems` (`:724-733`); Trade Convoys accepts 0
    (`:1318-1343`, inputs `:1330`). Also apply the same rule to War Funding (`:1403-1408`, choosing 0 dice to reroll
    = no effect ⇒ require at least 1 die, and the note is not playable when there is no die to reroll). Creuss IFF
    (`:283-293`): apply the rule only if its card text names a target that can be missing; if unclear, leave it and
    write the question in `## Result`.
  - Docs: append a general point after `C_promissory_notes.md:30` (`promissory-notes-general/11`):
    "[U] A promissory note with no legal target cannot be played." `src: user 2026-12-08`; rewrite
    `political-favor/6` (`:193-194`) and `trade-convoys/6` (`:281-282`) as `[U]` in place; append
    `; user 2026-12-08` to `military-support/5` (`:178-179`) and `promise-of-protection/6` (`:210-211`).
- Point ids are positional (`tests/test_pax_ruling_coverage.py`); rewrite in place, append only at the end of a section.
- Parallel builders T-0234/T-0235 edit `tests/pax_rulings_status.json` - touch only your entries.

## Steps

1. `reactions_agenda.py` (+ `agenda_phase.py` if needed) - Construction Rider production gated by Minister of Industry.
2. `promissory_pax.py` - Political Favor needs a space dock; Trade Convoys reduction ≥ 1; War Funding ≥ 1 die.
3. Docs as above; `docs/rules/R67.md` / R section lines describing these PAX cards if they state the old behaviour.
4. Tests: Construction Rider with / without the law; Political Favor refused without a dock; Trade Convoys 0 refused
   (invert `tests/factions/test_flows_pax_notes.py::test_pax_trade_convoys_accepts_a_zero_reduction`); War Funding
   0 refused; Bribery 0 votes refused; Ragh's Call Saar-previous refused. `@pax_ruling` on each; update
   `tests/pax_rulings_status.json` (new general point: test or `not-engine` with reason).

## Done when

- The six cases above hold through the API; the playability check hides the refused notes (not offered in the UI).

## QA

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/factions/test_flows_pax_notes.py tests/test_promissory_play.py tests/test_agenda_phase.py tests/rulings_general/test_rulings_ac_agenda_riders.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py
uv run ruff check src/core/hooks/reactions_agenda.py src/core/hooks/promissory_pax.py src/core/agenda_phase.py
uv run mypy src/core/hooks/reactions_agenda.py src/core/hooks/promissory_pax.py src/core/agenda_phase.py
```

If a named test file does not exist, use the one covering that module and say so in `## Result`.

## Out of scope

- PAX agendas decisions (separate ticket), official cards, `frontend/**`.

## Result

Scope was changed twice by the user during the block; the final behaviour is:

- **K7 (Construction Rider, final user answer).** The PAX rider gives **no** PRODUCTION: the official
  ruling relies on the official Minister of Industry text, which the PAX Minister of Industry does not
  have. Code unchanged (`reactions_agenda.py` has no diff; the `construction-rider/4` point rewritten
  in place to `[U]`). A test now pins "no production grant opened".
- **K8 (Bribery).** Matches today's behaviour (a player with 0 cast votes cannot play it). Point
  `bribery/2` → `[U]`, text unchanged, `; user 2026-12-08` added. Test added.
- **K12 (Ragh's Call).** Matches today's behaviour (a planet the Saar player controlled before the gain
  does not trigger it). Point `ragh-s-call/1` → `[U]`, text unchanged, `; user 2026-12-08` added. Test added.
- **K15 (notes with no legal target, final user answer).** One rule for every note: a note with no legal
  target cannot be played. Implemented for Political Favor only (needs a space dock). Trade Convoys keeps
  a 0 reduction legal (L72 a) - `trade-convoys/6` became `[U]` in place (text unchanged, `; user
  2026-12-08` added; see the review round below), `test_pax_trade_convoys_accepts_a_zero_reduction`
  untouched. War Funding unchanged (no >= 1 die rule).
- **Creuss IFF.** Left unchanged: its text has no named target that can be missing (a tactical-action
  movement/adjacency modifier, no chosen system or ship), so the general rule does not apply to it. No
  open question.
- Docs: new general point `[U] A promissory note with no legal target cannot be played.` (`src: user
  2026-12-08`), rewritten `political-favor/6` as `[U]`, appended `; user 2026-12-08` to
  `military-support/5` and `promise-of-protection/6`, plus the R67 §67.13 Political Favor sentence.

### Changed files

- `src/core/hooks/promissory_pax.py` - `_favor_condition` refuses Political Favor when the holder has no
  space dock (`_dock_systems`, the existing central read).
- `docs/rules_pax/C_promissory_notes.md` - general point + the four points above.
- `docs/rules_pax/C_action_cards.md` - `bribery/2` and `construction-rider/4` rewritten as `[U]`.
- `docs/rules/R67.md` - §67.13 Political Favor sentence (the other `R67.md` hunk in the worktree is a
  parallel ticket's K11 change, not this one).
- `tests/test_pax_action_cards.py` - Bribery (no cast vote) and Construction Rider (no grant) tests;
  `_rider_act` gained a `structure` argument.
- `tests/factions/test_flows_pax_notes.py` - Political Favor without a dock (API playability),
  Ragh's Call with a Saar-previous planet, shared `_to_agenda_reveal` helper.
- `tests/pax_rulings_status.json` - removed the now-cited entries `bribery/2`, `construction-rider/4`,
  `political-favor/6`, `ragh-s-call/1` (only my entries).
- `docs/tickets/T-0236-pax-audit-action-cards-notes.md` - `status`, QA path, this Result.

Point id correction: the ticket named `promissory-notes-general/11`; the actual positional id (slug drops
"(general)") is `C_promissory_notes/promissory-notes/11`. The new general point is that id, cited by the
Political Favor test.

### QA

```
uv run pytest -q tests/test_pax_action_cards.py tests/factions/test_flows_pax_notes.py tests/test_promissory_play.py tests/test_agenda_phase.py tests/rulings_general/test_rulings_ac_agenda_riders.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py
```
`197 passed, 1 failed`. The single failure is
`test_pax_literal_guard.py::test_every_occurrence_is_classified_with_its_count`, caused by parallel
tickets' worktree edits: unclassified `conscription`/`conventions` reads in
`src/core/hooks/agendas_pax_1.py:most_with_choose` (T-0237) and the `argentcommander` literal count in
`src/core/hooks/factions/argent.py` (T-0235). None of the reported scopes is in this ticket's files;
without them the set is green (the other eight files passed, and `tests/test_tickets.py` passes with
T-0236 in the worktree).

`tests/test_flow_coverage.py` does not exist; used `tests/factions/test_flow_coverage.py` (ticket QA line
updated accordingly).

```
uv run ruff check src/core/hooks/reactions_agenda.py src/core/hooks/promissory_pax.py src/core/agenda_phase.py
```
`All checks passed!`

```
uv run mypy src/core/hooks/reactions_agenda.py src/core/hooks/promissory_pax.py src/core/agenda_phase.py
```
`Success: no issues found in 3 source files`

Also run on the two changed test files: `ruff` clean, `mypy` clean.

Skipped: none of the listed commands; frontend untouched.

### Anti-vacuity

- Political Favor: with the dock check disabled
  (`if False and not _dock_systems(...)`), `test_pax_political_favor_needs_a_space_dock` failed at
  `tests/factions/test_flows_pax_notes.py:272: assert not playable`; after restoring the check both
  Political Favor tests are green (`2 passed`).
- Construction Rider: with a temporary grant opened by `_const_pax_reward`,
  `test_pax_construction_rider_space_dock_gives_no_production` failed at
  `tests/test_pax_action_cards.py:1003: assert after.production_grant is None`; the probe was reverted
  (`reactions_agenda.py` has no diff) and the test is green.
- Bribery and Ragh's Call only record today's behaviour (no production change); their tests fail if the
  gate is removed (Bribery: `vote.votes >= 1`; Ragh's: `previous == owner`), but no code was changed.

### Review round (2026-12-08)

- `tests/test_pax_action_cards.py` Construction Rider test: the law fixture now asserts it is the PAX
  version (`law.raw["variantSource"] == "absol"`, and its `text1` has no "places a space dock" clause)
  before it is put into `decks.agenda_laws`.
  - Deviation from the review note: `bsp_minister_industry` cannot be the law id. In the PAX content set
    the law replaces the official card **in place** under its canonical id (R67 §67.8), so the deck and
    `decks.agenda_laws` use `minister_industry`; `agenda_phase.agenda_def(pax_registry,
    "bsp_minister_industry")` is `None` (the Black Spectrum agenda entry is not in the PAX manifest and
    the PAX entry in play is the Absol one, `variantSource: absol`). Setting that id would be inert data.
    The intent - prove the test uses the PAX law, not the official base card - is now checked directly.
- `docs/rules_pax/C_promissory_notes.md`: `trade-convoys/6` class `[C]` → `[U]`, same position, text
  unchanged.
- `tests/pax_rulings_status.json`: removed `C_leaders/rickar-rickani/2` (the Winnu test cites it through
  `@pax_ruling`); the guard allows it (`test_pax_ruling_coverage.py` green).
- Winnu third-player case recorded in T-0233's `## Result` (that ticket owns the test).

Review QA:

```
uv run pytest -q tests/factions/test_winnu.py tests/test_pax_action_cards.py tests/factions/test_flows_pax_notes.py tests/test_pax_ruling_coverage.py
```
`90 passed in 14.03s`; `ruff` and `mypy` on `tests/factions/test_winnu.py` and
`tests/test_pax_action_cards.py`: clean.

