# PAX rulings audit 2026-12-08: the user's decisions

Source: the user's answers in `REPORT.md` (same folder), 2026-12-08. Every line below is a user decision (`[U]`,
`src: user 2026-12-08`) to be written into `docs/rules_pax/*.md` and implemented in the next session. "Follows"
lists the H/L items that the answer settles by itself. Items the user did not answer keep today's behaviour (a).

## Conflicts (K)

| # | Card / topic | Decision | Follows |
|---|---|---|---|
| K1 | Ixthian Artifact, a 0 on the die | **b** A 0 reads as 10, so it is the 7-10 result (research), not destruction. | — |
| K2 | Colonial Redistribution | **b** The controller splits the removed units over 1 or more home-system planets, as the card says. | H6 b |
| K3 | Control tokens on agenda cards | **b** Control tokens are not component limited: no pool, no shortage (`R_control.md:26`). | L1 b |
| K4 | Ties broken "in speaker order" | **b** The speaker chooses one of the tied players (Absol FAQ `SOURCE_absol_faq.md:59-60`). | H7 b, H19 b |
| K5 | Ceasefire colour ban (Pax Magnifica, Bellum Gloriosum) | **b** The ban covers transactions only; the "For" hand-over may give a player their own colour. | H22 b |
| K6 | Objectives "outside of your home system" | **a** Only the scoring player's home system is excluded (keeps the decision of 2026-12-05 for every such card). | H29 a |
| K7 | Construction Rider production clause | **Revised by the user 2026-12-08:** no production at all. The official ruling relies on the official Minister of Industry text ("when you place a space dock ... PRODUCTION"); the PAX Minister of Industry (`absol_minsindus`, the law in play in a PAX game) has no such clause and the PAX card says nothing about production. | — |
| K8 | Bribery, a vote before playing | **a** The official condition stays: the player must have cast at least 1 vote. | — |
| K9 | C_agendas intro vs Covert Legislation data | **a** The intro sentence is wrong (Covert Legislation repeats the official text); the rulings stay. Fix the intro. | — |
| K10 | Magen Defense Grid, who assigns the hit | **b** The Magen owner chooses which ground force the hit goes to (as the card says). | H36 b |
| K11 | Prototype War Sun II, duration | **a, user's wording (confirmed):** "that action" is any action (strategic, tactical, component), and the effect lasts that whole action, i.e. in practice to the end of the turn. A combat does not end it. | H42 b, L91 a |
| K12 | Ragh's Call, reading control | **a** Keep R67's reading: the planet "was not controlled by the Saar player" before the gain. | H33 a |
| K13 | Darktalon Treilla, purge | **b** The card stays in play and is purged at the end of the game round, as printed. Darktalon Treilla cannot be used again while it waits in play (user 2026-12-08). | L42 b |
| K14 | The Reaping vs Marionettes | **a** Control tokens on facedown plots count for The Reaping. | L118 a |
| K15 | Promissory notes with no legal target | **One rule for every note: a note with no legal target cannot be played** (user's follow-up answer: a). Exception confirmed by the user 2026-12-08: a Trade Convoys reduction of 0 stays legal ("to a minimum of 0" on the card). | L62 a, L64 b, L66 a, L72 a |
| K16 | Valkyrie Particle Weave, "the rift roll" | **a** Keep the ruling: clause 1 is the G'hom Sek'kus text, so it keeps that commander's official rules (gravity rift roll on leaving a rift, destinations in the active system, no exhaust). Not a copy error; the audit overstated it. Optional: reword the point so it says why. | H40 a |
| K17 | Trrakan Aun Zulok (PAX Argent commander), remote unit abilities | **User 2026-12-08:** the remote clause is a buff to every unit ability, not only SPACE CANNON: units in systems with the player's command token adjacent to the active system may roll ANTI-FIGHTER BARRAGE, SPACE CANNON and BOMBARDMENT. Replaces the [C] reading of C_leaders.md:404-405 ("in practice means SPACE CANNON"). | — |

## Frequent (H), answered directly

| # | Card | Decision |
|---|---|---|
| H6 | Colonial Redistribution | **b** (same as K2). |
| H13 | Ixthian Artifact (attached point) | **User's wording:** the player who controls Mecatol Rex has the 1 VP; when another player gains control of Mecatol Rex, they gain the 1 VP and the previous holder loses it. The point follows Mecatol Rex's controller. |
| H25 | Preservation of Historical Sites | **b** The player decides each time whether to explore; the law forbids exploring without paying the influence but never forces exploring. |

## New PAX relic texts (user 2026-12-08, final)

The PAX game uses these texts for three Thunder's Edge relics (official text kept, user clauses added; bold = new):

- **The Silver Flame:** "The Silver Flame may be exchanged as part of a transaction. ACTION: Roll 1 die. If the
  result is a 10, gain 1 victory point and purge this card. Otherwise, purge your home system and all units in it
  and **place this card next to the game board**; you cannot score public objectives. Put The Fracture into play if
  it is not already. **You may score public objectives while you control a planet in a player's home system.**"
  The card next to the board belongs to nobody: it cannot be traded or used again; it only records the restriction.
  "A player's home system" = any player's home system.
- **Metali Void Armaments:** official text + "**At the start of a round of space combat, you may purge this card to
  roll 1 die for each system on the game board that contains no planets and no frontier token. On a 3-10, your
  opponent must immediately assign 1 hit to their non-fighter ships. Assign any excess hits to your non-fighter
  ships.**" (user 2026-12-08: non-fighter ships on both sides)
- **Metali Void Shielding:** official text + "**When 1 of your non-fighter ships would be destroyed due to any hit
  or effect, you may purge this card to cancel that ship's destruction.**"

- **The Forgotten** (Sigma, the 30th PAX relic, user's text): "ACTION: Exhaust this card to produce up to 2 units in
  any system that contains 1 of your space docks. Reduce the combined cost of the produced units by 4. Then, give this
  card to the player other than you with the fewest victory points (ties are broken by initiative order)."

## Rare (L)

No answer needed: an empty L row keeps today's behaviour. The L rows tied to a K answer follow it (table above).

| # | Card / topic | Decision | Follows |
|---|---|---|---|
| L51 | Rickar Rickani (PAX commander), flagship clause | **User 2026-12-08:** the two clauses stack. A flagship fighting the player holding the Custodians token in Mecatol Rex, the Winnu home system or a legendary-planet system gets +4 (+2 for the location, +2 for the flagship); each clause alone still gives +2, and several location conditions still give one +2 (F_winnu 46-47). | — |
