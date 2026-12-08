---
id: T-0237
title: PAX audit decisions - agendas (Colonial Redistribution split, speaker breaks ties, Ceasefire ban, optional exploring) and recorded points
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game: Colonial Redistribution lets the controller split the removed units over 1 or more home-system
planets; when Conventions of War or Regulated Conscription tie on "most planets", the speaker chooses among the tied
players; the Ceasefire colour ban applies only to transactions; under Preservation of Historical Sites the player
decides each time whether to explore (and pay). Ixthian Artifact (0 reads as 10, the VP follows Mecatol Rex),
control tokens without a pool and the "outside of your home system" objectives keep today's behaviour, now recorded
as user decisions.

## Context

- User decisions: `docs/rules_pax/audit_2026-12-08/DECISIONS.md` K1, K2/H6, K3/L1, K4/H7/H19, K5/H22, K6/H29, K9,
  H13, H25. Every rewritten point keeps its position (`tests/test_pax_ruling_coverage.py`), `[C]`/`[B]` → `[U]`,
  `src: ...; user 2026-12-08`.
- Rulings report (2026-12-08, orchestrator session), behaviour changes:
  - K2: `docs/rules_pax/C_agendas.md:145` (`colonial-redistribution/3`). Code `src/core/hooks/agendas_pax.py:378-439`
    offers one planet; make it a split (the controller assigns each removed unit group to one of their home-system
    planets; the form must allow one planet for all). Rewrite `tests/test_pax_agendas_0.py::test_colonial_redistribution`.
  - K4: `C_agendas.md:188` (`conventions-of-war/2`), `:519` (`regulated-conscription/1`). Code
    `src/core/hooks/agendas_pax_1.py:234-247` (`_most_with`, used at `:1204`, `:1499`) takes the first tied player in
    speaker order; make it a speaker decision when tied (pattern: `src/core/agenda_tally.py:331-404`). No tie ⇒ no
    question. Tests in `tests/test_pax_agendas_1.py` (:1381, :1635) + a tie case each.
  - K5: `C_agendas.md:687` (`pax-magnifica-bellum-gloriosum/4`). Code `src/core/hooks/agendas_pax_4.py:1354-1379`
    (`pax_no_own_ceasefire`) forbids every receipt via `promissory_notes.can_receive`; scope it to transactions
    (`src/core/transaction.py:554` is the transaction caller) - implementation choice is yours (context flag or a
    check in the transaction path), but Mahact's hook on the same point (`src/core/hooks/factions/mahact.py:440`) must
    keep working. Flip `tests/test_pax_agendas_4.py::test_pax_magnifica_for_gives_the_ceasefire_to_another_player`
    (:712, :728-730): allowed outside a transaction, refused inside one.
  - H25: `C_agendas.md:696` (`preservation-of-historical-sites/2`). Code: cost hook `agendas_pax_4.py:1566-1585`,
    `src/core/exploration.py:127-179, 1253-1258`, `src/core/invasion.py:807-812` - while the law adds a cost, the
    exploration becomes an optional offer to the player (explore and pay / decline); without the law nothing changes
    (exploring stays mandatory per `docs/rules_tirules/R_invasion.md:31`). The point's `src` records that the user
    overrides that ruling for this law. Change `test_preservation_charges_for_exploring_industrial_and_cultural_planets`
    (:1072); add decline and accept cases; the bot answers the offer (`tests/engine/test_legal_windows.py`).
- Recorded only (code already matches):
  - K1: `C_agendas.md:316` (`ixthian-artifact/8`) → "The 0 on the d10 counts as 10, so a 0 is the 7-10 result and
    grants research, not destruction." Add a test rolling 10 → research. `docs/rules/R51.md:223-225`: add the 0 = 10 note.
  - H13: `C_agendas.md:318` (`ixthian-artifact/9`) → "The player who controls Mecatol Rex has the 1 VP; when another
    player gains control of it, they gain the VP and the previous holder loses it." Code `agendas_pax_1.py:813-862`
    matches. Fix the stale `docs/rules/R51.md:228-231` (omits the gain on control gained).
  - K3: `C_agendas.md:40` (`agendas/9`) → "Control tokens on a law are not component limited: there is no pool and no
    shortage." (`src: tirules R_control.md#Notes; user 2026-12-08`).
  - K6: `docs/rules_pax/C_objectives.md` card points `:161, :166, :208, :217, :284, :331, :356` → `[U]` with
    `user 2026-12-08` appended to `src` (keep `user 2026-12-05` where present). The general point `:24`
    (`objectives/2`) stays `[C]`, only `user 2026-12-08` appended to its `src`.
  - K9: `C_agendas.md:18-19` intro sentence → "Covert Legislation repeats its official text (`absol_covert` is the
    official text split into `target` and `text1`, plus one sentence about Emergency Session), so its section keeps
    the official rulings." Do not claim it is the only one.
- Parallel builders: T-0234 (muaat/leaders/letnev/technologies_pax), T-0235 (argent/battle/invasion_bombard/rules_hooks),
  T-0236 (reactions_agenda/promissory_pax/promissory_play). Do not touch their files; touch only your entries in
  `tests/pax_rulings_status.json`.

## Steps

1. K2, K4, K5, H25 code + tests (API flow for each new decision window in `tests/test_flows_agenda.py` or the PAX
   agenda flow file; every new window must pop up in the UI as a generic offer/decision and appear in the Activity feed).
2. Docs for all items above.
3. `@pax_ruling` markers on new/changed tests; `tests/pax_rulings_status.json` updated.

## Done when

- The four behaviour changes hold through the API; the recorded points are `[U]`; guards green.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_agendas_1.py tests/test_pax_agendas_3.py tests/test_pax_agendas_4.py tests/test_flows_agenda.py tests/test_exploration.py tests/test_invasion.py tests/test_transaction.py tests/test_promissory_play.py tests/test_pax_objectives_public.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core
uv run mypy src/core
```

If a named test file does not exist, use the one covering that module and say so in `## Result`.

## Out of scope

- X-89 at agenda destructions (T-0239), official agendas, `frontend/**` (generic windows only).

## Result

Status: review. All four behaviour changes are in `core/`, the recorded points are `[U]`, QA green.

### Changed files

Code
- `src/core/hooks/agendas_pax.py` (K2): Colonial Redistribution asks one home-system planet per
  removed unit group (`planet1..N`, the same planet may be picked for all); the controller places
  each group on its own planet.
- `src/core/hooks/agendas_pax_1.py` (K4): `_most_with` returns every tied leader;
  `_give_most_planet_note` gives straight to a single leader and fires the speaker's decision
  (`agendas:most_planets:pax:choose`) on a tie; `most_with_choose` queues the note for the speaker's
  pick. Conscription and Conventions of War use it.
- `src/core/promissory_notes.py`, `src/core/transaction.py` (K5): `can_receive`/`giveable`/`transfer`
  take `transaction=False` by default and the hook context carries the flag; `transaction.py`
  validates and applies with `transaction=True`. `pax_no_own_ceasefire` forbids only transaction
  receipts. Mahact's Hubris hook ignores the flag, so it keeps covering every hand-over.
- `src/core/exploration.py` (H25): split payment planning from paying
  (`_payment_plan` / `can_pay_exploration_cost` / `pay_exploration_cost`), `start_exploration`
  fires `exploration:paid:choose` for every costed planet (auto-pay fallback when no component
  offers the choice), new `explore_paying` / `grant_planet`; `_gain_pending` reuses `grant_planet`.
- `src/core/hooks/agendas_pax_4.py` (H25): `sites_paid_exploration` - the law's "explore and pay /
  do not explore" mandatory decision (offered only when the influence is affordable), pays through
  `exploration.explore_paying`, writes an Activity note for either answer and never drops a
  deferred invasion control gain on decline.

Tests
- `tests/test_pax_agendas_0.py` (K2 split), `tests/test_pax_agendas_1.py` (K4 tie + no-tie cases,
  K1 roll-10 test, H13 marker), `tests/test_pax_agendas_3.py` (K3 marker),
  `tests/test_pax_agendas_4.py` (K5 flip, H25 accept/decline/no-law cases),
  `tests/test_flows_agenda.py` (K2, K4, K5 over the real API), `tests/engine/test_legal_windows.py`
  (H25 bot answer), `tests/pax_rulings_status.json` (my now-cited `todo` entries removed).
- `@pax_ruling` markers: `C_agendas/agendas/9`, `colonial-redistribution/3`,
  `conventions-of-war/2`, `ixthian-artifact/8`, `ixthian-artifact/9`, `regulated-conscription/1`,
  `pax-magnifica-bellum-gloriosum/4`, `preservation-of-historical-sites/2`.

Docs
- `docs/rules_pax/C_agendas.md`: intro (K9), control tokens (K3), Colonial Redistribution (K2),
  Conventions of War + Regulated Conscription (K4), Pax Magnifica (K5), Preservation (H25),
  Ixthian Artifact 0 = 10 (K1) and the attached VP (H13).
- `docs/rules_pax/C_objectives.md` (K6): seven card points `[C]` -> `[U]` with `user 2026-12-08`;
  the general `objectives/2` stays `[C]` with `user 2026-12-08` added.
- `docs/rules/R51.md` §51.8-51.11: the 0 = 10 note, the control-gain wording of the attached VP,
  the split, the speaker tie, the transaction-only Ceasefire ban, the optional paid exploration.

### QA

```bash
uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_agendas_1.py tests/test_pax_agendas_3.py \
  tests/test_pax_agendas_4.py tests/test_flows_agenda.py tests/test_exploration.py \
  tests/test_invasion.py tests/test_transaction.py tests/test_promissory_play.py \
  tests/test_pax_objectives_public.py tests/test_activity.py tests/test_pax_ruling_coverage.py \
  tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py
# 492 passed in 33.61s
uv run pytest -q tests/engine/test_legal_windows.py
# 39 passed in 3.23s
uv run ruff check src/core
# All checks passed! (one earlier run in this session hit an E501 in T-0238's own
# src/core/destruction.py while that builder was editing it; the file is not mine)
uv run mypy src/core
# Success: no issues found in 279 source files
```

- `tests/test_promissory_notes.py` does not exist: `tests/test_promissory_play.py` covers the
  module (and `test_transaction.py` the transfer path).
- `tests/test_flow_coverage.py` lives at `tests/factions/test_flow_coverage.py`.
- `ruff check src/core` once hit an E501 in `src/core/destruction.py` (T-0238's file, edited by the
  parallel builder during this session); the final runs are clean and that file was not touched.

### Anti-vacuity

- K2 (`tests/test_pax_agendas_0.py::test_colonial_redistribution`,
  `test_pax_agendas_0.py::test_colonial_redistribution_one_planet_for_all`,
  `tests/test_flows_agenda.py::test_pax_colonial_redistribution_split_through_api`): with the form
  reverted to one pick per unit GROUP the split test failed at `assert moved.get(first, {}).get("p1",
  {}) == {"infantry": 1, "mech": 1}` (`{'infantry': 1}`), the one-planet test at
  `assert moved.get(first, {}).get("p1", {}) == {"infantry": 2, "mech": 1}` (`{'infantry': 1, 'mech':
  1}`) and the flow test at `assert keys[:3] == ["unit1", "unit2", "unit3"]`
  (`['unit1', 'unit2', 'player']`). Restored: all pass.
- K4 (`test_pax_agendas_1.py::test_conventions_of_war_tie_goes_to_the_speaker`,
  `test_pax_agendas_1.py::test_regulated_conscription_tie_goes_to_the_speaker`,
  `test_flows_agenda.py::test_pax_conventions_of_war_tie_goes_to_the_speaker_through_api`): with
  `_give_most_planet_note` giving to `tied[0]` the tests failed at `assert len(tie) == 1` (`[]`)
  and `No offer 'Speaker breaks the tie for the most planets'`. Restored: pass.
- K5 (`test_pax_agendas_4.py::test_pax_magnifica_for_gives_the_ceasefire_to_another_player`): with
  the `transaction` guard removed the test failed at `assert
  promissory_notes.can_receive(state, "p1", "p1_cf")` (False). Restored: passes. The flow test
  `test_pax_ceasefire_colour_ban_covers_transactions_only` pins the transaction 422.
- H25 (`test_pax_agendas_4.py::test_preservation_charges_for_exploring_industrial_and_cultural_planets`,
  `tests/engine/test_legal_windows.py::test_preservation_of_historical_sites_paid_exploration_has_a_bot_answer`):
  with `start_exploration` paying automatically again the state test failed with `StopIteration`
  (no offer to read) and the bot test at `assert [offer.player_id for offer in state.pending_offers]
  == ["p1"]` (`[] == ['p1']`). Restored: both pass.
- K1/H13/K3 are recorded-only points (the code already matched): their tests document the current
  behaviour, no production change to revert.

### Review fixes (round 2)

1. H25 order: `exploration._continue` queues a run of free planets together (the player still
   chooses their order, so `tests/test_exploration.py` is unchanged) and PAUSES at a costed planet;
   the law's answer resumes the rest through `exploration.resume_exploration`, keeping the caller's
   order. Test: `test_pax_agendas_4.py::test_preservation_paid_planet_pauses_the_rest_of_the_exploration`
   (both orders) - with the pause disabled it fails at `assert state.exploration is None`
   (`ExplorationState(...)` instead). Restored: passes.
2. K4 tie tests answer `p1` - the tied player speaker order would NOT pick (p2 is the speaker, order
   `[p2, p3, p1]`) - and assert the note and the feed entry land on `p1`; new bot test
   `tests/engine/test_legal_windows.py::test_pax_speaker_planet_tie_offer_has_a_bot_answer` plays
   the speaker's offer through `legal_actions`. With the window reverted to the old speaker-order
   pick the state tests fail at `assert len(tie) == 1` (`[]`), the flow test with `No offer 'Speaker
   breaks the tie ...'` and the bot test at `assert len(ties) == 1` (`0 == 1`). Restored: pass.
3. K2 per-unit split: the form now has one pick per removed UNIT (`unit1..N`, so 2 infantry may go
   1/1), and picking the same planet for all still works; tests
   `test_colonial_redistribution` (split) and `test_colonial_redistribution_one_planet_for_all`, the
   flow test updated; `C_agendas.md` and `R51.md` wording match ("each removed unit ... the same
   planet may be picked for all"). Anti-vacuity in the K2 bullet above.
4. H25 decline with a deferred invasion gain:
   `test_pax_agendas_4.py::test_preservation_declining_still_gains_the_invaded_planet` - with the
   decline grant disabled it fails at `assert state.systems["113"].planet_owners[industrial] ==
   "p1"` (`'p2' == 'p1'`). Restored: passes. `C_agendas.md` Preservation of Historical Sites point
   now cites `tirules R_invasion.md#Notes` and says the user overrides it for this law.
5. H25 + Discretionary Spending: `_menu_buy` does not prompt again while a paid-exploration decision
   is pending, and the law's answer resumes the same player's menu
   (`_resume_spending_menu`). Test:
   `test_discretionary_spending_menu_waits_for_the_exploration_decision` - with the wait removed the
   only open offer list contains the menu prompt as well
   (`['Preservation...', 'Discretionary Spending: spend trade goods']`). Restored: passes.
6. K4: tied options are filtered by `promissory_notes.giveable` (only receivers who can actually get
   a note), and the speaker's pick writes an `ability_notes` entry (`detail` "the speaker settles
   the tie for the player with the most planets", `victim` = the pick). Both tie tests assert that
   exact entry; with the note disabled they fail at `assert any(...)` (`False`). Restored: pass.
7. K1 test docstring now names the seed actually used (3, not 5).
8. K5 the other direction:
   `test_flows_agenda.py::test_pax_ceasefire_own_colour_allowed_outside_a_transaction` gives a
   player their own-colour Ceasefire through the Conventions of War forced hand-over (an offer, not a
   deal). With the ban re-applied to every hand-over the option is absent and the test fails at
   `assert note in values` (`'lgy_cf' in ['red_an', 'red_cf', ...]`). Restored: passes.

QA after the fixes: the ticket suite -> **492 passed**; `tests/engine/test_legal_windows.py` -> **39
passed**; `ruff check src/core` -> All checks passed (one intermediate run hit an E501 in T-0238's
`src/core/destruction.py` while that builder edited it); `mypy src/core` -> 279 files, no issues.
Note: two `tests/test_invasion.py::test_pax_x89_*` cases failed once during a full run while the
parallel builder was rewriting `src/core/destruction.py`; they pass on every rerun (file unchanged by
me).

### Open questions

- H25 makes every influence-costed exploration a window, including the "explore" item of
  Discretionary Spending's paid menu while Preservation is For: the player first pays the menu's
  trade goods, then answers the law's influence decision. Rules-consistent ("never forces
  exploring") but it is a second window on one intent - say if the menu should charge both at once.
- The Ceasefire ban now applies to `can_receive` only when the caller says `transaction=True`;
  a future non-transaction route that should be banned has to pass the flag.
