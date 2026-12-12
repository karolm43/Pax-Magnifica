# Text-vs-code v3 - wave S-12 (T-0364): Omega variants, action_cards:general, leaders:solhero

Suspects, not findings. Read-only classification; no code changed, no suite run.
Omega keys of disabled sources are classified only (disabled content) and were
never reviewed against code (ticket docs/tickets/T-0364-text-vs-code-v3-110-keys.md:24).

## Source lines used for this slice

- docs/audit/text_vs_code_v2/SUMMARY.md:189-201 - the 11 Omega keys (action_cards:counterstroke_omega to technologies:yin_spinner_omega).
- docs/audit/text_vs_code_v2/SUMMARY.md:203-209 - the 2 no-component keys (action_cards:general, leaders:solhero); :211-212: the omega keys are disabled content.
- docs/audit/full_app_review_2026-12-11/wave2_text_vs_code.md:201-204 - same 53/44/11/2 breakdown; :229 - this slice V3-6 = these 13 keys; :231-233 - V3-6 lands first to calibrate canonical coverage.
- Ticket: docs/tickets/T-0364-text-vs-code-v3-110-keys.md:18-24.

Start point was graphify query (confirmed by grep/read; graph is a map, not evidence).
Negative searches, stated so the absence is checkable: rg _omega in assets/data and src/core/hooks returns
no *_omega id/alias/registration for any of the 11 keys (only the yin_spinner_omega.jpg image filename,
assets/data/technologies/pok.json:1043, plus unrelated little_omega/omegaphase/naalu_mech_omega content);
rg action_cards:general in src/ returns no matches. Note: the Omega glyph is spelled out in this file
because this shell mangles non-ASCII on write; quotes are otherwise verbatim.

## Verdicts

Counts: match 1 / mismatch 0 / n.a. 12 (11 disabled Omega variants + 1 no-component bucket).

| key | canonical component or class | verdict | evidence (file:line + shortest quote) |
|---|---|---|---|
| action_cards:counterstroke_omega | disabled variant of action_cards:counterstroke - disabled content, ruling-only heading, no own component | n.a. | Ruling docs/rules_tirules/C_action_cards.md:72 Counterstroke Omega (empty section); base replaced at :68 Counterstroke (replaced by Omega). Base asset only: assets/data/action_cards/action_cards.json:1103 alias counterstroke, :1109 source codex1. No omega source in assets/enabled_sources.json:1-8. Code not reviewed. |
| action_cards:hack_election_omega | disabled variant of action_cards:hack - disabled content (alias pair hack_omega/hack_election_omega, SUMMARY.md:75-77) | n.a. | docs/rules_tirules/C_action_cards.md:235 Hack Election Omega, :237 The speaker votes before the player that played Hack Election Omega. Base asset only: assets/data/action_cards/action_cards.json:1148 alias hack, :1154 source codex1. SUSPECT for director: v1 official packet says live hack is the Omega version per its docstring (docs/audit/text_vs_code/official/action_cards_rulings.md:6); possible folded-in enabled component - flagged, not reviewed here. |
| action_cards:insider_information_omega | disabled variant of action_cards:insider - disabled content (alias pair insider_omega, SUMMARY.md:75-77) | n.a. | docs/rules_tirules/C_action_cards.md:275 Insider Information Omega (empty section). Base asset only: assets/data/action_cards/action_cards.json:1175 alias insider, :1182 source codex1. |
| leaders:yinagent_omega | disabled variant of leaders:yinagent (Brother Milor Omega, itself replaced by Omega-Omega) | n.a. | docs/rules_tirules/F_yin.md:69 Brother Milor Omega (replaced by Omega-Omega) (Agent), :72 Brother Milor Omega may only be used during the action phase. Base asset only: assets/data/leaders/pok.json:492 id yinagent, :508 source pok. |
| leaders:yinagent_omega2 | disabled variant of leaders:yinagent (Brother Milor Omega-Omega) | n.a. | docs/rules_tirules/F_yin.md:82 Brother Milor Omega-Omega (Agent), :84 may only be used when a unit is destroyed during combat. Same base asset assets/data/leaders/pok.json:492 id yinagent; no yinagent_omega2 asset id. |
| leaders:yincommander_omega | disabled variant of leaders:yincommander (Brother Omar Omega) | n.a. | docs/rules_tirules/F_yin.md:100 Brother Omar Omega (Commander); v1 quote from the replaced section at :98 they may produce one, two or three infantry. Base asset only: assets/data/leaders/pok.json:862 id yincommander, :872 source pok. |
| leaders:yincommander_omega2 | disabled variant of leaders:yincommander (second spelling of the same Omega ruling) | n.a. | Same ruling section docs/rules_tirules/F_yin.md:100-103, :103 cannot be chosen in order to gain the generic version by using Brother Omar (the v1 omega2 quote, docs/audit/text_vs_code/official/yin_rulings.md:10). No separate yincommander_omega2 asset id - suspect duplicate spelling of the row above. |
| leaders:yinhero_omega2 | disabled variant of leaders:yinhero (Dannel of the Tenth Omega - Quantum Dissemination Omega) | n.a. | docs/rules_tirules/F_yin.md:111 Dannel of the Tenth Omega - Quantum Dissemination Omega (Hero), :113 A total of three infantry may be placed. Base asset only: assets/data/leaders/pok.json:1337 id yinhero, :1351 source pok. No yinhero_omega key exists in the 110, only omega2 (SUMMARY.md:198). |
| promissory_notes:acquiescence_omega | disabled variant of promissory_notes:acq (Acquiescence Omega) | n.a. | docs/rules_tirules/F_winnu.md:18 Acquiescence Omega (Promissory Note), :20 they will not gain a trade good from their commander ability. Base asset only: assets/data/promissory_notes/promissory_notes.json:169 alias acq, :173 source base. |
| promissory_notes:greyfire_mutagen_omega | disabled variant of promissory_notes:greyfire (Greyfire Mutagen Omega) | n.a. | docs/rules_tirules/F_yin.md:30 Greyfire Mutagen Omega (Promissory Note), :32 may receive Greyfire Mutagen Omega in a transaction during a ground combat. Base asset only: assets/data/promissory_notes/promissory_notes.json:186 alias greyfire, :190 source base. |
| technologies:yin_spinner_omega | disabled variant of technologies:yso (Yin Spinner Omega) | n.a. | docs/rules_tirules/F_yin.md:50 Yin Spinner Omega (Technology), :52 The two infantry must be placed together. Base asset only: assets/data/technologies/pok.json:1033 alias yso, :1040 source base; sole omega string is the image filename at :1043 yin_spinner_omega.jpg. |
| action_cards:general | no component - ruling-only general bucket | n.a. | Whole evidence is the v1 packet: docs/audit/text_vs_code/pax/action_cards_rulings.md:5 Packet carries a rulings section only, no card text and no code, so there is nothing to compare. rg action_cards:general in src/ returns no matches. Nothing to map to a canonical component; calibrates the ruling-only rows of S-07..S-11. |
| leaders:solhero | mapped component - itself: leaders:solhero (Jace X, Helio Command Array) | match | The unclear row exists only in rulings packets (docs/audit/text_vs_code/official/sol_rulings.md:5, heading only); main packets verdict match (SUMMARY.md:207-209). Asset: assets/data/leaders/pok.json:1267 id solhero, :1276 Remove each of your command tokens from the game board and return them to your reinforcements. Then, purge this card., :1281 source pok (enabled, assets/enabled_sources.json:3). Code: src/core/hooks/factions/sol.py:604 register_effect leaders HERO, docstring :608-609 repeats the asset text, :610-612 loops all systems calling command_tokens.remove_from_board. Caveat from v1 (docs/audit/text_vs_code/pax/sol.md:10): purge is the generic hero-use path, not inside this function - match at suspect level, not a fresh full review. |

## Notes for the director

- All 11 Omega keys share one shape: a distinct Omega/Omega-Omega ruling heading in docs/rules_tirules/ (base heading marked replaced by Omega), and no asset entry and no registration under any *_omega id. Per ticket they are classified disabled content only; the base (non-Omega) canonical components above are enabled (codex1/pok/base) but were not code-reviewed here.
- Single suspect worth a look later: hack_election_omega - the v1 official packet claims live hack already is the Omega version (docs/audit/text_vs_code/official/action_cards_rulings.md:6); if true, that one key is a folded-in enabled component, not disabled content. Flagged, not decided.
- yincommander_omega / yincommander_omega2 appear to be two spellings of the one Brother Omar Omega ruling section; counted as spelled (2 keys), same class.
- leaders:solhero shows a rulings-packet unclear can hide a main-packet match under the identical key - the calibration point named in wave2_text_vs_code.md:231-233 for slices S-07..S-11.
