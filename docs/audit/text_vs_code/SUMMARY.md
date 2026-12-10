# Text vs code audit - summary (T-0285)

Built from 180 result files: 81 in `official/`, 99 in `pax/`, 2241 rows in total. Each reader saw one packet
(card text, the rulings section, quoted code lines) and answered `match` / `mismatch` / `missing` / `unclear` per
component.

## 1. How to read this

These are **suspects, not findings**. Before any ticket, `director` checks the card text in `assets/`, the ruling
in `docs/rules_tirules/`, and the code itself. A row can be wrong for three reasons: the packet quotes a call but
not the body of the helper it calls, the number lives in a table the packet does not print, or a Polish docstring
reached the reader as mojibake.

`pax/` is the **PAX content set**, not "PAX cards": 576 of its 855 components are byte-identical to official ones
and are labelled `official (also in PAX)` here. The rest are `PAX-changed` (259) or `PAX-only` ( 20). When the
official read and the PAX read of the same identical component disagree, the component also appears under
"Conflicting reads" - that is a low-confidence signal, not two pieces of evidence.

## 2. Counts

Raw rows:

| content set | match | mismatch | missing | unclear | total |
| --- | --- | --- | --- | --- | --- |
| official | 721 | 4 | 1 | 312 | 1038 |
| pax (identical to official: 576, changed: 259, only: 368) | 705 | 10 | 2 | 486 | 1203 |
| total | 1426 | 14 | 3 | 798 | 2241 |

Deduped: 17 suspect rows -> 12 keys -> **11 distinct components**. `abilities:the_tribuni` accounts for 5 rows
(2 component shards plus the 3 "The Tribunii (ruling section)" blocks in `keleres{a,m,x}_rulings.md`). Ten of the
11 are identical-to-official; one (`agendas:arbiter`) is PAX-changed.

No generic technology, promissory note or PAX-only component produced a distinct suspect. The only `pax-only`
rows are the Tribuni ruling duplicates, so the `PAX-only` column of the ranking is empty.

## 3. Ranked suspects

Order: action cards, agendas (played most), then faction components. Generic technologies and promissory notes
had no suspect rows at all.

| key | label | verdict | text clause | code file:line | spot-check |
| --- | --- | --- | --- | --- | --- |
| action_cards:scramble | official (also in PAX) | missing | "That player rerolls all of their dice." | `src/core/hooks/reactions_invasion.py:795-800` | REAL, known ⚠ gap: Anti-Fighter Barrage resolves without a pause, so it cannot be rerolled |
| action_cards:fire_team | official (also in PAX) | mismatch | "Reroll any number of your dice." | `src/core/hooks/reactions_combat.py:1587-1604`, effect guard at `:1571` | FALSE: the form needs at least 1 die; zero dice would be a no-op |
| action_cards:f_researched | official (also in PAX) | mismatch (PAX read only) | "Spend 4 trade goods to research 1 technology." | `src/core/hooks/action_cards_economy.py:155` | not checked: the docstring allows a discount below 4 TG, the packet ruling forbids it |
| agendas:arbiter | PAX-changed | mismatch | "...swap 1 of their strategy cards" at the end of the strategy phase | `src/core/hooks/agendas_pax_2.py:938` | not checked: the window fires at `STRATEGY_CARD_CHOSEN / AFTER`; the official law shares that trigger |
| abilities:the_tribuni | official (also in PAX) | mismatch | "choose a Keleres hero ... take that faction's home system, command tokens, and control tokens" | `src/core/hooks/factions/keleres.py:206`, `:119` | not checked: the id registers setup technologies instead |
| abilities:incursion | official (also in PAX) | mismatch | "...you may flip that breach" (singular) | `src/core/hooks/factions/crimson.py:262-266` | not checked: the form accepts 1..all breaches in the system |
| units:deepwrought_mech | official (also in PAX) | mismatch | "you may move it and any of your infantry on its planet" | `src/core/hooks/factions/deepwrought.py:994` | not checked: moves 1..all mechs on that planet |
| leaders:nekrohero | official (also in PAX) | mismatch (PAX read only) | "gain 1 technology that matches the specialty of that planet." | `src/core/hooks/factions/nekro.py:851-853`, `:904-905` | FALSE: `optional=True` only covers the no-tech case; the effect raises when a matching tech exists |
| leaders:nomadhero | official (also in PAX) | mismatch (PAX read only) | "At the end of that game round, purge this card." | `src/core/hooks/factions/nomad.py:516` | REAL, documented `⚠ ASSUMPTION (RULES.md 62.21)`: purged on use, effect lasts to the end of the round |
| abilities:reclamation | official (also in PAX) | mismatch (PAX read only) | "You may place 1 PDS and 1 space dock from your reinforcements on Mecatol Rex." | `src/core/hooks/factions/winnu.py:206-220` | REAL, **user decision 2026-12-09**: both structures, not one alone; `:219` also offers single-structure options |
| units:absol_naaz_mech_space | official (also in PAX) | missing (PAX read only) | "If this unit is in the space area of the active system, it is also a ship." | `src/core/combat.py:36`, `src/core/hooks/factions/naaz.py:410-411` | not checked: the hook covers `naaz_mech_space`, the PAX id only appears in the flip set |

### Conflicting reads

Identical-to-official components where the two readers disagreed. Of the four spot-checked here two came out
REAL and two FALSE, so a conflict on its own does not predict the answer.

| key | official read | pax read | spot-check |
| --- | --- | --- | --- |
| action_cards:fire_team | mismatch | match | FALSE (PAX read is closer) |
| action_cards:f_researched | unclear | mismatch | not checked |
| units:deepwrought_mech | mismatch | match | not checked |
| units:absol_naaz_mech_space | unclear | missing | not checked |
| leaders:nekrohero | match | mismatch | FALSE |
| leaders:nomadhero | match | mismatch | REAL |
| abilities:reclamation | match | mismatch | REAL (user decision) |

## 4. Spot-check

Five rows checked against `assets/` text and the code. **3 of 5 real (2 of them already marked ⚠ in code), 2
false** - treat the list above as leads, not findings.

| row | result | what was checked |
| --- | --- | --- |
| `action_cards:scramble` | REAL | The card window accepts Space Cannon and Bombardment; the docstring at `reactions_invasion.py:795-800` admits Anti-Fighter Barrage resolves in the engine without a pause, so its dice can never be rerolled. Known ⚠ gap. |
| `leaders:nomadhero` | REAL wording difference, already documented | `nomad.py:516` carries `⚠ ASSUMPTION (RULES.md 62.21)`: purged on use, effect lasts to the end of the round. The card purges at the end of the round. It only matters if something reads the card between use and round end. |
| `leaders:nekrohero` | FALSE | The technology input is `optional=True` only so the no-tech case can be answered; `nekro.py:904-905` raises unless a matching technology is chosen when one exists. |
| `action_cards:fire_team` | FALSE (practically) | The card says "any number"; the form (`reactions_combat.py:1604`) and the effect guard (`:1571`) require at least 1 die. Playing it for zero dice does nothing anyway. |
| `abilities:reclamation` | REAL (user decision 2026-12-09) | The text places both structures; `winnu.py:219` also offers each one alone when both are placeable. `docs/rules_tirules/F_winnu.md:8-10` says nothing about partial placement. Decision: both structures. **Open sub-case:** only one structure placeable (e.g. no PDS left in reinforcements) is not decided. |

## 5. Notable `unclear` signals

| signal | where | why it is worth a look |
| --- | --- | --- |
| PAX public objective thresholds | `src/core/objective_progress.py:62-72` vs `docs/audit/text_vs_code/pax/public_objectives.md` | The table gives 4/8/6/2/4/3 where the PAX card texts say 5 (`become_legend`), 9 (`command_armada`), 7 (`expand_borders`), 3 (`make_history`), 2 (`master_science`), 2 (`revolutionize`). The table comment says the numbers come from AsyncTI4 and match the official text; the packet cuts `ObjectiveLogic(...)` before its arguments, so a PAX override elsewhere cannot be ruled out. |
| `technologies:ffac2` | `src/core/hooks/factions/saar.py:179`, `docs/audit/text_vs_code/pax/saar.md:13` | The hook is registered with `variant=variants.BLACK_SPECTRUM` inside a PAX packet. Whether PAX inherits that gate is not visible from the packet. |
| `units:absol_naaz_mech_space` | `src/core/hooks/factions/naaz.py:410-411` | The ship-role hook returns `naaz_mech_space`, not the PAX id, so the variant may get the flip but not the ship role. Already a suspect in section 3. |

## 6. Packet gaps (why 798 rows are `unclear`)

- **Rulings-only packets.** `secret_objectives_rulings.md` (116 rows), `public_objectives_rulings.md` (105),
  `keleres*_rulings.md` (80/44/28) quote ruling prose with no component text and no code, so the reader can only
  answer `unclear` (the Tribuni blocks are the one exception, because they repeat a clause already in a card
  packet).
- **Numbers hidden in unquoted constants.** The threshold table or `TRIBUNI_TECHS` value is printed, but the
  call that consumes it (`ObjectiveLogic(...)`, `add_setup_technologies(...)`) is cut before its arguments.
- **Helper bodies not quoted.** Registration lines are quoted, the form and the effect are quoted, the helper
  between them is not (`_structure_options`, `_variants`, `obj()`, `_specialty_techs`). Several "form accepts
  too much" rows may be neutralised by the helper.
- **Legendary-planet bodies not quoted.** A component can appear only as a constant in a set
  (`FLIP_SIDE_UNIT_IDS` for `absol_naaz_mech_space`), so a clause looks missing while the code lives elsewhere.
- **Attachments and explores** often have neither card text nor code in the packet (`explores.md`: 111 rows).
- **Headers count the group, not the file.** Each shard (`action_cards_3.md`, `keleresx_rulings.md`) holds a
  slice, so "the packet shows no code" can be a shard artefact rather than a real gap.

Recommendation for `src/audit/text_vs_code.py` (T-0284, not done here): quote the helper or resolver body next to
each call site; print the official card text inside ruling packets; print the whole `ObjectiveLogic(...)` call;
state the per-file row count in the header. Reader notes also came back as mojibake, so the packet should declare
UTF-8 (or the prompts should ask for ASCII quotes).
