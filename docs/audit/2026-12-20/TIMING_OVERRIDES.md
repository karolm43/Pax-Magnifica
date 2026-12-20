# Reaction timing overrides checked against the rules authority (T-0824)

Date: 2026-12-20. Repo commit at check: `c181aebc`.
Scope: the four `declare_reaction(points=...)` overrides whose coded points differ from the
text-derived points (`classify_window(card.window)` in `src/core/game_events.py:734-779`, used by
`spec_for` in `src/core/reaction_cards.py:239-258`). Authority: card text in
`assets/data/action_cards/`, official rulings in `docs/rules_tirules/`, PAX 1.1 rulings in
`docs/rules_pax/` (authority order in a PAX game: card text -> `docs/rules_pax/` -> tirules ->
`docs/rules/R<NN>.md`, `docs/rules_pax/README.md:8-9`).

`ruling=` values below are paste-ready for the T-0825 call sites. Multiple official ids are joined
with `", "`; PAX ids carry the `pax:` prefix so the guard dispatches on corpus (see
"Paste-ready `ruling=` values and corpora").

## Verdicts

| Card | Content set | Asset text | Ruling id (source) | `ruling=` (paste-ready) | `reason=` (one line) | Coded points | Correct points | Verdict |
|---|---|---|---|---|---|---|---|---|
| Emergency Repairs (`emergency`) | official | `assets/data/action_cards/action_cards.json:256-257`: window "At the start or end of a combat round"; text "Repair all of your units that have SUSTAIN DAMAGE in the active system." | tirules `C_action_cards/emergency-repairs/1`, `/2`, `/3` (`docs/rules_tirules/C_action_cards.md:157-161`) | `C_action_cards/emergency-repairs/1, C_action_cards/emergency-repairs/2, C_action_cards/emergency-repairs/3` | `Rulings /1-/3 add Space Cannon Offense step and end of last round; parser misses 'or end of a round'.` | `(COMBAT_ROUND, START)`, `(COMBAT_ROUND, END)`, `(COMBAT_STEP, START)` (`src/core/hooks/reactions_combat.py:558-566`) | Same three: start of a combat round; end of the last round of a space combat; Space Cannon Offense step (ctx `step="space_cannon_offense"`) | **code right** |
| Salvage (`salvage`) | PAX 1.1 (`bsp_salvage`) | `assets/data/action_cards/black_spectrum.json:123-124`: window `At the start of the "Assign Hits" step of a space combat`; text "Capture each of your opponent's ships that is destroyed during this step. Then, gain 1 trade good for each non-fighter ship you captured in this way." | PAX `C_action_cards/salvage/1` (`docs/rules_pax/C_action_cards.md:207-208`); `R67.md` section 67.10 (`docs/rules/R67.md:425`, `:442-443`) | `pax:C_action_cards/salvage/1` | `Assign Hits step start is the opponent's HITS_ASSIGNED/BEFORE pause (PAX /1, R67 67.10), not HITS_ASSIGNED/START.` | `(HITS_ASSIGNED, BEFORE)`, subject `OTHER`, condition `_salvage_pax_condition` (`src/core/hooks/reactions_combat.py:1738-1741`) | `(HITS_ASSIGNED, BEFORE)` at the opponent's Assign Hits pause | **code right** |
| Bribery (`bribery`) | PAX 1.1 (`bsp_bribery`) | `assets/data/action_cards/black_spectrum.json:87-88`: window "After the votes cast on an agenda are tallied"; text "Spend any number of trade goods. For each trade good spent, add 2 additional votes to your total." | PAX `C_action_cards/bribery/3` (`docs/rules_pax/C_action_cards.md:36-37`); section preamble `docs/rules_pax/C_action_cards.md:29-30` (played after the votes are tallied, so the speaker-vote rulings are dropped) | `pax:C_action_cards/bribery/3` | `PAX preamble: played after votes are tallied, before outcome-changing effects (PAX /3); COUNTED pause.` | `(AGENDA_OUTCOME_RESOLVED, DURING)` (`_COUNTED`, `src/core/hooks/reactions_agenda.py:1084`; declaration `:1195-1201`) | `(AGENDA_OUTCOME_RESOLVED, DURING)` at the COUNTED pause (votes tallied, pending outcome set, before resolution) | **code right** |
| Confusing Legal Text (`confusing`) | PAX 1.1 (`bsp_confusing_legal`) | `assets/data/action_cards/black_spectrum.json:60-61`: window "When an agenda outcome would be resolved"; text "You may choose to be treated as the player who cast the most votes for that outcome, if able. The player who previously had the most votes is treated as having the most votes after you. If you are the elected player, you may also choose 1 player to become the elected player instead." | PAX `C_action_cards/confusing-legal-text/2` (`docs/rules_pax/C_action_cards.md:49-50`); official `C_action_cards/confusing-legal-text/3` (`docs/rules_tirules/C_action_cards.md:54`) | `pax:C_action_cards/confusing-legal-text/2` | `Before Drive the Debate / outcome resolution and after additional votes (PAX /2); WHEN is only a hook in _resolve.` | `(AGENDA_OUTCOME_RESOLVED, DURING)` (`_COUNTED`, `src/core/hooks/reactions_agenda.py:1084`; declaration `:1274-1280`) | `(AGENDA_OUTCOME_RESOLVED, DURING)` (the "outcome would be resolved" pause while COUNTED) | **code right** |

## Paste-ready `ruling=` values and corpora

- Format: official ids (no prefix) are ids of `tests/rulings.py`; `pax:` ids are `docs/rules_pax/`
  ids `<file>/<heading slug>/<index>` (`docs/rules_pax/README.md:58-60`). Several official ids in one
  value are separated by `", "` (only Emergency Repairs has more than one).
- The guard must dispatch on corpus because ids collide across the two corpora:
  - Official `C_action_cards/bribery/3` is a different ruling: "A player may spend zero trade goods
    when they play *Bribery*" (`docs/rules_tirules/C_action_cards.md:27`), not the PAX timing point.
  - Official `C_action_cards/confusing-legal-text/2` is "played after any effects that allow a player
    to cast additional votes" (`docs/rules_tirules/C_action_cards.md:53`) and lacks the PAX point's
    "before a hidden agenda is revealed" clause; the PAX id `C_action_cards/confusing-legal-text/2`
    is the combined point (`docs/rules_pax/C_action_cards.md:49-50`).
  - Official `C_action_cards.md#Salvage` is empty (`docs/rules_tirules/C_action_cards.md:482-483`);
    the PAX id has no official counterpart.

## Justification

- **Emergency Repairs (official).** The card window parses to `(COMBAT_ROUND, START)` only (verified
  via `classify_window`), while it says "start **or end** of a combat round". Ruling /1 allows the
  start of the first round and the **Space Cannon Offense** step (the `COMBAT_STEP/START` point, held
  to `step="space_cannon_offense"` by `_emergency_position`, `reactions_combat.py:517-529`); ruling
  /2 puts repairing this combat's damage at the **end of the last round** (the `COMBAT_ROUND/END`
  window opens only at `CombatStep.DONE`, `reactions_combat.py:496-499`); ruling /3 places the play at
  the end of the combat round, which is why it cannot pre-empt *Direct Hit*.
- **Salvage (PAX).** The parser turns the phrase "At the start of the 'Assign Hits' step" into
  `(HITS_ASSIGNED, START)` (verified), an engine moment that never opens. The start of the Assign
  Hits step is the first `HITS_ASSIGNED/BEFORE` pause of the opponent per R67 section 67.10 (`:425`,
  `:442-443`) and PAX Salvage /1. Subject `OTHER` plus `window.subject == opponent`
  (`reactions_combat.py:1721-1735`) restrict the window to the opponent's hit assignment.
- **Bribery (PAX).** "tallied" is unclassified by the parser (`classify_window` returns `None`,
  verified). Tallying is the Resolve Outcome step (`docs/rules_tirules/R_agenda_phase.md:14`); the
  engine tallies in `_close_count` -> `_conclude`, which sets `pending_outcome` and step `COUNTED`
  (`src/core/agenda_phase.py:988-1026`), and that pause is exactly the
  `(AGENDA_OUTCOME_RESOLVED, DURING)` window (`reactions_agenda.py:221-224`). PAX point /3 puts
  Bribery before effects that change the outcome (Confusing Legal Text, Hack Election), enforced by
  `not _outcome_changed(state)` in `_bribery_pax_ok` (`reactions_agenda.py:1136-1155`). Same reading
  recorded in T-0115 (`docs/tickets/T-0115-pax-action-and-plot-cards.md:93`).
- **Confusing Legal Text (PAX).** The parser yields `(AGENDA_OUTCOME_RESOLVED, WHEN, would=True)`
  for "would be resolved" (verified), but no reaction window opens at `WHEN`: `WHEN` is a hook fire
  inside `_resolve` after the speaker confirmed (`agenda_phase.py:1237`). The pre-resolution reaction
  window is the COUNTED pause, opened as `(AGENDA_OUTCOME_RESOLVED, DURING)`
  (`reactions_agenda.py:221-224`), before `_resolve` records the law and discards the shown
  Covert Legislation card (`agenda_phase.py:1253-1254`) and before Drive the Debate runs
  (`agenda_phase.py:1238`). That matches PAX ruling /2 (played after additional-vote effects, before
  a hidden agenda is revealed) and official ruling /3 (before Drive the Debate may be scored). Same
  reading recorded in T-0115 (`docs/tickets/T-0115-pax-action-and-plot-cards.md:91`).

## Conflicts and corrections

None. `docs/rules/R54.md` has statements only for Emergency Repairs (54.10,
`docs/rules/R54.md:47-48`, citing `C_action_cards` Emergency Repairs) and Confusing Legal Text (54.5,
`docs/rules/R54.md:24-25`, existing window provider stays as it is); it is silent on Salvage and
Bribery. No contradiction, so `R54.md` is unchanged.

## Assumptions

None. Every verdict rests on an asset window text plus a tirules ruling id, a PAX ruling id with
`src` card/R67, or the PAX card text with a PAX ruling (`docs/rules_pax/README.md:8-9`).

## Test evidence (timing-relevant)

- Emergency Repairs /1, /2, /3: `tests/rulings_general/test_rulings_ac_combat_move.py:355` (`/1`),
  `:367` (`/2`), `:383` (`/3`).
- PAX Salvage /1: `tests/test_pax_action_cards.py:2840-2844` (`@pax_ruling` covers `/1`, `/2`, `/3`).
- PAX Bribery /3: `tests/test_pax_action_cards.py:1930`.
- PAX Confusing Legal Text /2: `tests/test_pax_action_cards.py:2081`.
- API scenarios (not timing-specific): `tests/factions/test_flows_absol.py:643`
  (Confusing Legal Text), `:711` (Salvage).
