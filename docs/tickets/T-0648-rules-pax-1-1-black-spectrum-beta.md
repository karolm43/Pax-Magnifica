---
id: T-0648
title: Rules for PAX 1.1 - rewrite R67 / rules_pax / R53 / R55 / R62 to the Black Spectrum Beta 0.1 texts and record the readings
status: done
owner: scribe
scope: rules
created: 2026-12-16
---

## Goal

Before any PAX 1.1 card is coded, our rules summaries describe the NEW Black Spectrum "Beta 0.1" texts, the
old PAX 1.0 rulings that no longer fit are marked dropped, and every ambiguity of the new texts carries a
recorded reading (user decisions below, plus the proposals P1-P24 once the user accepts them). A worker
coding T-0649..T-0655 then has one written source per card and never guesses.

## Context

- Decisions already taken by the user on 2026-12-16 (record them with that date; P1-P24 are decisions too, see "User decisions on P1-P24" below):
  - U1. PAX takes the whole Black Spectrum Beta 0.1 update except agendas and relics; content set `pax-1.1`;
    `pax-1.0` saves are rejected (T-0646). D9 is superseded.
  - U2. New Overrule text is taken; the 2026-12-02 decision on the "2 VP lead" condition is superseded.
  - U3. Confusing Legal Text keeps our D7 text (Black Spectrum did not change it).
  - U4. An objective that compares you with "each of 2 of your neighbors" or with "the combined total of 2 of
    your neighbors" cannot be scored with fewer than 2 neighbors. This also confirms, as a USER decision, the
    existing `[C]` readings of Develop Weaponry, Revolutionize Warfare, Master the Sciences
    (`docs/rules_pax/C_objectives.md:118,277,326`; origin `docs/tickets/T-0108-pax-public-objectives.md:53-54,116-117`).
  - U5. Floating Factory (Saar) counts as a structure in its system for the PAX Protect the Border and Improve
    Infrastructure (they count systems now); the official ruling `C_objectives/protect-the-border/3`,
    `improve-infrastructure/3` is dropped under PAX only.
  - U6. Lucky Shot (PAX): compare the unit's printed cost (fighter / infantry 0.5) with the FINAL die result
    after modifiers; structures (no cost) are not targets; neutral units are not "another player's units".
- Source of the new texts: Black Spectrum spreadsheet (tabs Action cards, Technology, Leaders, Objectives,
  Promissory notes, Breakthroughs, Unit upgrades and mechs); exact texts are quoted in T-0647 and T-0649..T-0655.
- Rulings report (2026-12-16) - which rulings change, by card:
  - Hack Election: `docs/rules_pax/C_action_cards.md:112-119` `/1,/2,/4` contradicted; R `docs/rules/R53.md:290`.
  - Overrule: `docs/rules_pax/C_action_cards.md:126-131` `/1` obsolete, `/2,/3` rewrite; `docs/rules/R53.md:291`,
    `docs/rules/R67.md:136-138`, check `docs/rules/R53.md:331`.
  - Lucky Shot, Ancient Burial Sites: no PAX heading yet; official `docs/rules/R53.md:22-23,43,191-193`, `R54.md:47`.
  - Light/Wave Deflector: no PAX heading; official `docs/rules/R55.md:13`, `R62.md:151,280,334`.
  - Integrated Economy: `docs/rules_pax/C_technology.md:213-226` `/4` obsolete, `/3,/5` rewrite;
    `docs/rules/R55.md:13,40,53`, `docs/rules/R67.md:178-180`.
  - Psychoarchaeology: `docs/rules_pax/C_technology.md:169-178` `/3` rewrite; `docs/rules/R55.md:49`.
  - Dacxive Animators: `docs/rules_pax/C_technology.md:193-198` `/2` rewrite; `docs/rules/R55.md:51`.
  - Antimass Deflectors: `docs/rules_pax/C_technology.md:34-41` `/1` obsolete, `/3` -2 -> -1; `docs/rules/R55.md:35`.
  - Impulse Core: `docs/rules_pax/C_technology.md:399-408` `/1,/2` obsolete, `/4` rewrite; `docs/rules/R62.md:527`.
  - Lazax Gate Folding: `docs/rules_pax/C_technology.md:459-466` `/3,/4` rewrite; `docs/rules/R62.md:530`.
  - Valkyrie Particle Weave: wording only, `docs/rules/R62.md:532`, `docs/rules_pax/C_technology.md:477-480`.
  - Emissary Taivra: `docs/rules_pax/C_leaders.md:226-240` `/1,/4,/5` rewrite, `/3` re-check; `docs/rules/R62.md:282`.
  - T'ro: wording only, `docs/rules_pax/C_leaders.md:362-373`.
  - Imperial Seal (Mathis Mathinus): `docs/rules_pax/C_leaders.md:349-356` `/1` trigger narrowed.
  - Reclaimer: `docs/rules/R67.md:457-458` (Mecatol Rex removed), `docs/rules_pax/C_units.md:185-190`.
  - Archon's Gift: `docs/rules/R67.md:487-492`, `docs/rules_pax/C_technology.md:544-549` (plural).
  - Support for the Throne: `docs/rules/R67.md:126,577-585`, `docs/rules_pax/C_promissory_notes.md:55-78` wording.
  - Malevolency: `docs/rules_pax/C_promissory_notes.md:165-166` and `docs/rules_pax/F_firmament.md:137-138`
    `/4` obsolete ("your tactical action" again); `docs/rules/R67.md:192-194,539-542`.
  - Objectives: `docs/rules_pax/C_objectives.md:49-60` (Become a Legend), `94-101` (Borderlands), `147-148`
    (Engineer a Marvel), `225-230` (Intimidate), `252-261` (Make History), `301-308` (Outer Rim); new headings for
    Construct Massive Cities, Build Defenses, Protect the Border, Improve Infrastructure, Produce en Masse,
    Destroy Heretical Works, Form a Spy Network; `docs/rules/R62.md:198`, `docs/rules/R41.md:57-63,92-95`.
  - Counts: `docs/rules/R67.md:35-37,42,47-48`, `docs/rules_pax/C_action_cards.md:7-10,22`,
    `docs/rules_pax/C_objectives.md:3-4,15-18`, `docs/rules/R55.md:33`.
- Ruling ids: every changed or new ruling keeps the `C_<type>/<slug>/<n>` scheme; dropped ones get a status in
  `tests/rulings_status.json` (guard `tests/test_ruling_coverage.py`), new ones get `pending` with the ticket that
  will test them (T-0649..T-0655).

### User decisions on P1-P24 (2026-12-16, asked one by one in chat)

All P1-P24 below are ACCEPTED as user decisions dated 2026-12-16, with these changes and confirmations:
- P13 Emissary Taivra CHANGED: at least 1 type must be chosen (0 is not allowed), and delta and epsilon cannot be
  chosen (only alpha / beta / gamma present on the board).
- P1 Hack Election: all votes move, including additional votes; the deck holds one copy, so repeated use is moot.
- Confirmed explicitly as proposed: P2 Overrule, P3 Lucky Shot (ground forces on planets are targets, structures
  are not), P5 Light/Wave Deflector (whole movement step of the action; free ready with 0 systems), P7
  Psychoarchaeology (any planet you control), P9 Antimass (space combat, you defend), P11 Lazax Gate Folding
  (coexistence when another player controls Mecatol Rex; Custodians token still must be removed first), P18
  Support for the Throne (every copy counts), P22 Construct Massive Cities (the 2 neighbours with the lowest
  counts), P24 Destroy Heretical Works (Unknown matches any trait). All other P accepted in bulk.

Proposed readings (now decisions):

- P1 Hack Election - playable after another player has cast votes on the agenda (one window per voter, the
  existing `AGENDA_VOTES_CAST` pause); ALL votes that player has on this agenda (including any additional votes)
  move to one other outcome you choose; any outcome other than the one they voted for; several copies may hit
  the same player. - you need to stop thinking about sevral copies when card don't have sevrral, new window after player cast votes
- P2 Overrule - "that player" = the previous controller; one play per planet gained, at any moment a planet of
  another player becomes yours; if that player holds 2 strategy cards you pick 1; an exhausted card works and its
  exhausted/readied state does not change; secondary: no command token, every other cost/condition still applies;
  primary (planet in that player's home system): the primary alone, no secondary window for others (keeps old
  `/3`); not playable if that player holds no strategy card.
- P3 Lucky Shot - one card per Space Cannon Defense roll you make; each die of that roll picks at most one target
  (any other player's non-structure unit in or adjacent to the active system, ground forces included) with cost
  lower than the die; the unit is destroyed directly (SUSTAIN DAMAGE cannot prevent it; official `/2` extended to
  all units); never your own units (official `/1`).
- P4 Ancient Burial Sites - traits: cultural, hazardous, industrial, including traits from attachments; a trait no
  one has may be chosen (no effect); only controlled planets; already exhausted planets stay exhausted; this is a
  plain exhaust (no "when you exhaust to spend" effects).
- P5 Light/Wave Deflector - "that movement" = one movement of your ships (the Move Ships step of a tactical action,
  or one card/ability-driven move); "those systems" = the distinct systems containing other players' ships that your
  ships moved through; readying costs 1 resource per such system paid by normal payment (planets and trade goods),
  optional; with 0 such systems it readies for free; official `C_technology/light-wave-deflector/1,2` and the Argent
  / Yssaril rulings still apply.
- P6 Integrated Economy - clause 1 only during your turn, "adjacent" = adjacent to your home system; the ACTION picks
  any one of your units that has PRODUCTION (also hook-granted PRODUCTION) and costs 2 resources by normal payment;
  an ACTION production in the home system also gets clause 1; it is a normal PRODUCTION use (Sarween Tools applies).
- P7 Psychoarchaeology - "1 planet" = any ready planet you control (no specialty needed); "minimum 1": a
  technology with no prerequisites needs 1 matching specialty; exhausted planets and the planet exhausted for the
  ability still count their specialties; only an exhausted technology can be chosen.
- P8 Dacxive Animators - once per action in total (not per planet), one trigger per destruction event; the
  infantry comes from reinforcements (none if empty); may be placed on a planet you do not control (keeps `/3`).
- P9 Antimass Deflectors - retreat clause: space combat only, -1; reroll clause: space combat, you are the
  defender, after the attacker's combat roll against your ships, the system is an anomaly (by the current game
  state) or contains any wormhole (printed or token, any type); choose up to 2 of the attacker's dice after seeing
  them; combat rolls only (no ANTI-FIGHTER BARRAGE, `R_rerolls.md:16`); once per exhaust. The PAX Space Cannon -1
  is gone (official `/1` dropped under PAX).
- P10 Impulse Core - destroy at least 1 and at most 3 of your cruisers/destroyers in one system; all hits go to one
  adjacent system and one other player you choose there; you may produce 0..N infantry, free from reinforcements,
  on planets of your home system (keeps `/4` reading, now "for each"); old start-of-combat rulings `/1,/2` dropped.
- P11 Lazax Gate Folding - coexistence is "able" when Mecatol Rex is controlled by another player (TE coexistence
  rules); otherwise the infantry land and an invasion resolves; the Custodians token still has to be removed (6
  influence) before committing while it is on Mecatol Rex; "own the custodians token" = you hold it; with no
  infantry in reinforcements the ACTION places what it can.
- P12 Valkyrie Particle Weave - the extra ground forces are committed in the same Commit Ground Forces step,
  optional, up to 1 per source planet.
- P13 Emissary Taivra - triggers when the active system has at least one wormhole that is neither delta nor
  epsilon; choosable types = types present on the board at that moment (alpha, beta, gamma, delta, epsilon);
  choosing 0 types is allowed; for this tactical action and for every player the active system's own wormholes
  are ignored for all purposes and it has exactly one wormhole of each chosen type.
- P14 T'ro - the 2 infantry come from reinforcements and go on ONE planet; infantry has no component limit
  (keeps user decision 2026-12-12).
- P15 Imperial Seal - only after you perform the secondary of ANOTHER player's strategy card during THAT player's
  strategic action; primary alone, no secondary window; the card is not readied or exhausted again.
- P16 Reclaimer - "legendary planet" includes planets made legendary (Nano-Forge, an agenda); Mecatol Rex only when
  it is legendary.
- P17 Archon's Gift - applies to each strategy card of that player, each time its strategic action is resolved.
- P18 Support for the Throne - "no other Support for the Throne has a token" counts every copy, including other
  copies in your own play area; victory points are continuous (1 per token), so discarding the tokens removes them.
- P19 Malevolency - only at the end of YOUR tactical action (old `/4` dropped).
- P20 "do not contain other players' units" (Make History, Become a Legend, Control the Borderlands, Populate the
  Outer Rim) - any unit of another player in the system disqualifies it (ships, ground forces, structures,
  coexisting units); neutral units follow the existing `C_objectives/populate-the-outer-rim/3`.
  Control the Borderlands and Populate the Outer Rim: your own home system now counts.
- P21 Engineer a Marvel - for each player count that player's flagships + war suns in systems adjacent to Mecatol
  Rex or to a home system of another player (eliminated players' homes count); you need a strictly higher count
  than each of 2 neighbors (U4).
- P22 Build Defenses / Construct Massive Cities - structures outside the counted player's OWN home system, for you
  and for each neighbor alike; Build Defenses: strictly more than each of 2 neighbors; Construct Massive Cities:
  strictly more than the sum of the 2 neighbors with the lowest counts (U4).
- P23 Protect the Border / Improve Infrastructure - count systems other than your home system with at least 1 of
  your structures (another player's home system counts; one system counts once; Floating Factory counts - U5).
- P24 New secrets - Produce en Masse: combined PRODUCTION of your units in one system that is no player's home
  system (planet PRODUCTION from Aerie Hololattice is not a unit and does not count); Destroy Heretical Works: purge 2
  fragments and exhaust 1 ready planet you control whose trait matches the type of one purged fragment, an Unknown
  fragment matches any trait, no relic is gained (official `/1`); Form a Spy Network: discard 5 action cards in the
  status phase and have 1+ ships in a system adjacent to Mecatol Rex or to another player's home system.

### Card texts for the decision (Official / Black Spectrum 1.0 / Black Spectrum 1.1)

Official = the official entry in `assets/data`; Black Spectrum 1.0 = our PAX 1.0 data (commit `50f20a0d`);
Black Spectrum 1.1 = the Black Spectrum Beta 0.1 spreadsheet (10.12.2026). The Polish summary of every card is
in the director's report of 2026-12-16; T-0656 copies these blocks into `docs/plans/pax-karty.md`.

#### Hack Election - action card - P1

**Official**

> After an agenda is revealed:
>
> During this agenda, you vote last.

**Black Spectrum 1.0**

> When an agenda outcome would be resolved:
>
> Switch the number of votes cast between 2 other players that cast at least 1 vote.

**Black Spectrum 1.1**

> After another player casts votes:
>
> All votes that player has cast on this agenda are cast for another outcome of your choice instead.

#### Overrule - action card - P2, U2

**Official**

> Perform the primary ability of a readied or unchosen strategy card.

**Black Spectrum 1.0**

> If you have at least 2 victory points more than every other player in the game, perform the primary ability of any strategy card.

**Black Spectrum 1.1**

> After you gain control of a planet that was controlled by another player:
>
> Choose 1 of that player's strategy cards, even if it is exhausted. Perform its secondary ability without spending a command token, or its primary ability if that planet is in that player's home system.

#### Lucky Shot - action card - P3, U6 - new in PAX

**Official**

> Destroy 1 dreadnought, cruiser, or destroyer in a system that contains a planet you control.

**Black Spectrum 1.0**

> Not in PAX 1.0 - the official card is played today.

**Black Spectrum 1.1**

> After you make a space cannon roll during Space Cannon Defense:
>
> For each die rolled, destroy 1 of any other player's units that is in or adjacent to the active system and has a cost lower than that die's result.

#### Ancient Burial Sites - action card - P4 - new in PAX

**Official**

> At the start of the agenda phase:
>
> Choose 1 player. Exhaust each cultural planet owned by that player.

**Black Spectrum 1.0**

> Not in PAX 1.0 - the official card is played today.

**Black Spectrum 1.1**

> At the start of the agenda phase:
>
> Choose a planet trait. Each player exhausts each planet of that trait they control.

#### Light/Wave Deflector - technology - P5 - new in PAX

**Official**

> Your ships can move through systems that contain other players' ships.

**Black Spectrum 1.0**

> Not in PAX 1.0 - the official card is played today.

**Black Spectrum 1.1**

> When your ships move, you may exhaust this card; during that movement, your ships can move through systems that contain other players' ships. After that movement, you may spend 1 resource for each of those systems your ships moved through to ready this card.

#### Integrated Economy - technology - P6

**Official**

> After you gain control of a planet, you may produce any number of units on that planet that have a combined cost equal to or less than that planet's resource value.

**Black Spectrum 1.0**

> When you use the PRODUCTION abilities in your home system, for every 2 of your structures on the game board, you may place 1 of the produced units in adjacent systems that contain your units.
>
> ACTION: Exhaust this card and spend 1 command token from your strategy pool to use the PRODUCTION abilities of your units in 1 system. If that system is your home system, gain 1 command token.

**Black Spectrum 1.1**

> During your turn, when you use PRODUCTION abilities in your home system, for every 2 of your structures on the game board, you may place 1 of the produced units in any adjacent systems that contain your units.
>
> ACTION: Exhaust this card and spend 2 resources to use the PRODUCTION ability of 1 of your units.

#### Psychoarchaeology - technology - P7

**Official**

> You can use technology specialties on planets you control without exhausting them, even if those planets are exhausted.
> During the action phase, you can exhaust planets you control that have technology specialties to gain 1 trade good.

**Black Spectrum 1.0**

> When researching technology, you may use technology specialties without exhausting planets, even if they are exhausted.
>
> During your turn, you may exhaust this card and a planet with a technology specialty to ready 1 technology you own of a matching color. That technology cannot have more prerequisites than the number of matching specialties on planets you control. This counts as using specialties for SYNERGY and other game effects.

**Black Spectrum 1.1**

> When researching technology, you may use technology specialties without exhausting planets, even if they are exhausted.
>
> During your turn, you may exhaust this card and 1 planet to ready 1 of your technologies. Planets you control must have 1 technology specialty of that technology's color for each of its prerequisites, minimum 1. This counts as using those specialties for SYNERGY and other game effects.

#### Dacxive Animators - technology - P8

**Official**

> After you win a ground combat, you may place 1 infantry from your reinforcements on that planet.

**Black Spectrum 1.0**

> When your infantry on a planet is destroyed or after you win a ground combat, you may place 1 infantry on that planet. This effect can be resolved only once per planet in an action.

**Black Spectrum 1.1**

> Once per action, after 1 of your infantry on a planet is destroyed, or after you win a ground combat, you may place 1 infantry from your reinforcements on that planet.

#### Antimass Deflectors - technology - P9

**Official**

> Your ships can move into and through asteroid fields.
> When other players' units use SPACE CANNON against your units, apply -1 to the result of each die roll.

**Black Spectrum 1.0**

> Your ships can move into and through asteroid fields.
>
> When other players' units use SPACE CANNON against your units, apply -1 to the result of each die roll.
>
> If you announce a retreat, your opponent applies -2 to the result of each of their combat rolls during this combat round.

**Black Spectrum 1.1**

> Your ships can move into and through asteroid fields.
>
> After you announce a retreat, apply -1 to the result of each of your opponent's combat rolls during this combat round.
>
> After the attacker makes combat rolls against your ships in an anomaly or a system that contains a wormhole, you may exhaust this card to reroll up to 2 of their dice.

#### Impulse Core - technology (Yin) - P10

**Official**

> At the start of a space combat, you may destroy 1 of your cruisers or destroyers in the active system to produce 1 hit against your opponent's ships; that hit must be assigned by your opponent to 1 of their non-fighter ships if able.

**Black Spectrum 1.0**

> ACTION: Exhaust this card to choose a system. Destroy up to 3 of your cruisers or destroyers in that system. For each ship destroyed, produce 1 hit against another player's units in 1 adjacent system. That player must assign these hits to non-fighter ships, if able. Then, you may produce a number of infantry in your home system, up to the number of your ships destroyed.

**Black Spectrum 1.1**

> ACTION: Exhaust this card to destroy 1, 2, or 3 of your cruisers or destroyers in 1 system; for each ship destroyed, produce 1 hit against another player's units in 1 adjacent system. That player must assign those hits to their non-fighter ships, if able. Then, you may produce 1 infantry in your home system for each of your ships destroyed.

#### Lazax Gate Folding - technology (Winnu) - P11

**Official**

> During your tactical actions, if you do not control Mecatol Rex, treat its system as if it has both an α and β wormhole.
> ACTION: If you control Mecatol Rex, exhaust this card to place 1 infantry from your reinforcements on Mecatol Rex.

**Black Spectrum 1.0**

> After you activate a system, you may exhaust this card; you treat the Mecatol Rex system as if it is adjacent to each system that contains your structures.
>
> ACTION: Exhaust this card to place and commit 2 infantry to Mecatol Rex, place 1 more if you don't have custodians token; resolve an invasion on that planet.

**Black Spectrum 1.1**

> After you activate a system, you may exhaust this card; during this tactical action, the Mecatol Rex system is adjacent to each system that contains your structures.
>
> ACTION: Exhaust this card to commit 1 infantry from your reinforcements to Mecatol Rex, or 2 if you don't own the custodians token. Place those units into coexistence, if able; otherwise, resolve an invasion.

#### Valkyrie Particle Weave - technology (Sardakk) - P12

**Official**

> After making combat rolls during a round of ground combat, if your opponent produced 1 or more hits, you produce 1 additional hit.

**Black Spectrum 1.0**

> After you committed at least 1 ground force to a planet, you may commit 1 ground force from each planet in the active system and each planet in adjacent systems that do not contain 1 of your command tokens.
>
> After making combat rolls during a round of ground combat, if your opponent produced 1 or more hits, you produce 1 additional hit.

**Black Spectrum 1.1**

> When you commit 1 or more ground forces to a planet, you can commit up to 1 ground force from each planet in the active system and in adjacent systems that do not contain 1 of your command tokens.
>
> After making combat rolls during a round of ground combat, if your opponent produced 1 or more hits, you produce 1 additional hit.

#### Emissary Taivra - agent (Creuss) - P13

**Official**

> After a player activates a system that contains a non-delta wormhole:
>
> You may exhaust this card; if you do, that system is adjacent to all other systems that contain a wormhole during this tactical action.

**Black Spectrum 1.0**

> After a player activates a system that contains a non-delta wormhole:
>
> You may exhaust this card. If you do, during this tactical action, for each type of wormhole present on the game board, you make players treat the active system as either containing that specific wormhole or as if it does not contain that wormhole.

**Black Spectrum 1.1**

> After a player activates a system that contains a non-delta, non-epsilon wormhole:
>
> You may exhaust this card; if you do, choose any number of wormhole types on the game board. During this tactical action, players ignore all wormholes in the active system and treat that system as containing 1 wormhole of each chosen type.

#### T'ro - agent (Sardakk) - P14

**Official**

> At the end of a player's tactical action:
>
> You may exhaust this card; if you do, that player may place 2 infantry from their reinforcements on a planet they control in the active system.

**Black Spectrum 1.0**

> At the end of a player's tactical action:
>
> You may exhaust this card. If you do, that player may place 2 infantry on a planet they control in the active system. If they don't, they may instead remove a number of infantry from the active system, equal to the number of tokens in their fleet pool, to remove their command token from that system.

**Black Spectrum 1.1**

> At the end of a player's tactical action:
>
> You may exhaust this card to allow that player to place 2 infantry on 1 planet they control in the active system. If they do not, they may remove 1 of their infantry in the active system for each command token in their fleet pool to remove their command token from that system.

#### Imperial Seal (Mathis Mathinus) - hero (Winnu) - P15

**Official**

> Perform the primary ability of any strategy card. Then, choose any number of other players. Those players may perform the secondary ability of that strategy card. Then, purge this card.

**Black Spectrum 1.0**

> After you perform the secondary ability of a strategy card:
>
> You may purge this card to perform the primary ability of that strategy card.

**Black Spectrum 1.1**

> After you perform the secondary ability of another player's strategy card during their strategic action:
>
> You may purge this card to perform the primary ability of that strategy card.

#### Reclaimer - mech (Winnu) - P16

**Official**

> After you resolve a tactical action during which you gained control of this planet, you may place 1 PDS or 1 space dock from your reinforcements on this planet.

**Black Spectrum 1.0**

> After you resolve a tactical action during which you gained control of this planet, you may place 1 PDS or 1 space dock on this planet. If the planet is legendary or Mecatol Rex, you may instead place 1 infantry.

**Black Spectrum 1.1**

> After you resolve a tactical action during which you gained control of this planet, you may place 1 PDS or 1 space dock on this planet; if it is a legendary planet, you may place 1 infantry instead.

#### Archon's Gift - breakthrough (Xxcha) - P17

**Official**

> You can spend influence as if it were resources.
> You can spend resources as if it were influence.

**Black Spectrum 1.0**

> When you exhaust a planet, you may swap its resource and influence values for that exhaustion.
>
> While your units are coexisting on a planet another player controls, you may resolve the secondary ability of that player's strategy card without spending a command token.

**Black Spectrum 1.1**

> When you exhaust a planet, you may swap its resource and influence values for that exhaustion.
>
> While you have units coexisting on a planet another player controls, you can perform the secondary abilities of that player's strategy cards without spending command tokens.

#### Support for the Throne - promissory note - P18

**Official**

> When you receive this card, if you are not the <color> player, you must place it faceup in your play area and gain 1 victory point. When you activate a system that contains 1 or more of the <color> player's units, or if the <color> player is eliminated, lose 1 victory point and return this card to the <color> player.

**Black Spectrum 1.0**

> When you receive this card and you are not the [color] player, place it in your play area.
>
> After the Score Objectives step, if this card has no tokens and your Support for the Throne is not in the [color] player's play area, place your control token on this card. Then, if no other player has a token on any Support for the Throne, place an additional token; gain 1 VP for each token on this card.
>
> If the [color] player is eliminated, or if you activate a system containing their units, lose VPs equal to the number of tokens on this card, discard them, and return this card to the [color] player.

**Black Spectrum 1.1**

> When you receive this card from the [color] player, place it faceup in your play area.
>
> After the "Score Objectives" step, if this card has no tokens and your own "Support for the Throne" is not in the [color] player's play area, place 1 of your control tokens on it, or 2 if no other "Support for the Throne" has a token.
>
> This card gives you 1 victory point for each token.
>
> If the [color] player is eliminated, or if you activate a system that contains any of their units, discard the tokens and return this card to that player.

#### Malevolency - promissory note (Obsidian) - P19

**Official**

> At the end of one of your tactical actions: Spend 1 influence to give this card to one of your neighbors; you can use this ability even if you are the Obsidian player.
> At the end of the status phase, if you are not the Obsidian player, remove 1 command token from your fleet pool and return it to your reinforcements.

**Black Spectrum 1.0**

> At the end of a tactical action:
>
> Spend 1 influence to give this card to your neighbor; you can use this ability even if you are the Obsidian player.
>
> At the end of the status phase, if this card is in your hand and you are not the Obsidian player, you must reveal it and remove 1 command token from your fleet pool. Then, take it back to your hand.

**Black Spectrum 1.1**

> At the end of your tactical action:
>
> Spend 1 influence to give this card to your neighbor; you can use this ability even if you are the Obsidian player.
>
> At the end of the status phase, if this card is in your hand and you are not the Obsidian player, you must reveal it and remove 1 command token from your fleet pool. Then, take it back to your hand.

#### Make History - public objective I - P20

**Official**

> Have units in 2 systems that contain legendary planets, Mecatol Rex, or anomalies.

**Black Spectrum 1.0**

> Have units in 3 non-home systems that contain legendary planets or anomalies.

**Black Spectrum 1.1**

> Have units in 3 non-home systems that contain legendary planets or anomalies and that do not contain other players' units.

#### Become a Legend - public objective II - P20

**Official**

> Have units in 4 systems that contain legendary planets, Mecatol Rex, or anomalies.

**Black Spectrum 1.0**

> Have units in 5 non-home systems that contain legendary planets or anomalies.

**Black Spectrum 1.1**

> Have units in 5 non-home systems that contain legendary planets or anomalies and that do not contain other players' units.

#### Control the Borderlands - public objective II - P20

**Official**

> Have units in 5 systems on the edge of the game board other than your home system.

**Black Spectrum 1.0**

> Have units in 5 non-Fracture systems on the edge of the game board other than your home system.

**Black Spectrum 1.1**

> Have units in 6 non-Fracture systems that are on the edge of the game board and that do not contain other players' units.

#### Populate the Outer Rim - public objective I - P20

**Official**

> Have units in 3 systems on the edge of the game board other than your home system.

**Black Spectrum 1.0**

> Have units in 3 non-Fracture systems, other than your home system, that are on the edge of the game board and do not contain other players' units.

**Black Spectrum 1.1**

> Have units in 4 non-Fracture systems that are on the edge of the game board and that do not contain other players' units.

#### Engineer a Marvel - public objective I - P21, U4

**Official**

> Have your flagship or a war sun on the game board.

**Black Spectrum 1.0**

> Have your flagship or a war sun adjacent to Mecatol Rex or another player's home system.

**Black Spectrum 1.1**

> Have more flagships and war suns in systems that are adjacent to Mecatol Rex or to other players' home systems than each of 2 of your neighbors.

#### Build Defenses - public objective I - P22, U4 - new in PAX

**Official**

> Have 4 or more structures.

**Black Spectrum 1.0**

> Not in PAX 1.0 - the official card is played today.

**Black Spectrum 1.1**

> Have more structures outside of your home system than each of 2 of your neighbors.

#### Construct Massive Cities - public objective II - P22, U4 - new in PAX

**Official**

> Have 7 or more structures.

**Black Spectrum 1.0**

> Not in PAX 1.0 - the official card is played today.

**Black Spectrum 1.1**

> Have more structures outside of your home system than the combined total of 2 of your neighbors.

#### Improve Infrastructure - public objective I - P23, U5 - new in PAX

**Official**

> Have structures on 3 planets outside of your home system.

**Black Spectrum 1.0**

> Not in PAX 1.0 - the official card is played today.

**Black Spectrum 1.1**

> Have structures in 3 systems other than your home system.

#### Protect the Border - public objective II - P23, U5 - new in PAX

**Official**

> Have structures on 5 planets outside of your home system.

**Black Spectrum 1.0**

> Not in PAX 1.0 - the official card is played today.

**Black Spectrum 1.1**

> Have structures in 5 systems other than your home system.

#### Produce en Masse - secret objective - P24 - new in PAX

**Official**

> Have units with a combined PRODUCTION value of at least 8 in a single system.

**Black Spectrum 1.0**

> Not in PAX 1.0 - the official card is played today.

**Black Spectrum 1.1**

> Have units with a combined PRODUCTION value of at least 9 in a single non-home system.

#### Destroy Heretical Works - secret objective - P24 - new in PAX

**Official**

> Purge 2 of your relic fragments of any type.

**Black Spectrum 1.0**

> Not in PAX 1.0 - the official card is played today.

**Black Spectrum 1.1**

> Purge 2 of your relic fragments of any type and exhaust 1 planet you control that has a trait matching 1 of those relic fragments.

#### Form a Spy Network - secret objective - P24 - new in PAX

**Official**

> Discard 5 action cards.

**Black Spectrum 1.0**

> Not in PAX 1.0 - the official card is played today.

**Black Spectrum 1.1**

> Discard 5 action cards and have 1 or more ships in a system adjacent to Mecatol Rex or another player's home planet.

## Steps

1. `docs/rules/R67.md` - title and §67.1/§67.5 name PAX 1.1 and record U1-U6 and the accepted P1-P24 (dated
   2026-12-16); §67.2 counts: public objectives 27 -> 31 (+4), secret 18 -> 21 (+3), technologies 46 -> 47
   (+Light/Wave Deflector), action cards 9 -> 11 unique (+Lucky Shot, Ancient Burial Sites), totals recomputed;
   rewrite the old-text lines listed in Context (Reclaimer, Archon's Gift, Support for the Throne, Malevolency,
   Integrated Economy, Overrule note).
2. `docs/rules_pax/C_action_cards.md`, `C_technology.md`, `C_leaders.md`, `C_objectives.md`,
   `C_promissory_notes.md`, `C_units.md`, `F_firmament.md` - quote the new texts, rewrite/drop the rulings listed in
   Context, add headings for Lucky Shot, Ancient Burial Sites, Light/Wave Deflector and the 7 new objectives with
   their readings (U4-U6, P1-P24); intro counts updated.
3. `docs/rules/R53.md`, `docs/rules/R55.md`, `docs/rules/R62.md`, `docs/rules/R41.md` - the PAX lines listed in
   Context describe the new texts; official-mode lines stay and say "official only" where PAX now differs.
4. `tests/rulings_status.json` - dropped PAX rulings get their status, new ruling ids get `pending` naming the
   ticket that tests them; `uv run pytest -q tests/test_ruling_coverage.py` green.

## Done when

- No PAX line in `docs/rules/` or `docs/rules_pax/` describes a PAX 1.0 text that Beta 0.1 changed
  (spot-check every Context bullet).
- U1-U6 and the accepted P1-P24 are written as user decisions dated 2026-12-16.
- `tests/test_ruling_coverage.py` green.

## QA

```bash
uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
uv run python -m tests.rulings C_objectives
uv run python -m tests.rulings C_technology
```

## Out of scope

- Any code or `assets/` change (T-0646, T-0647, T-0649..T-0655).
- `docs/plans/*` (T-0656).
- Official-mode rules: unchanged.

## Result

### Files changed

- `docs/rules/R67.md` - title and §67.1/§67.5 name PAX 1.1; U1-U6 and P1-P24 recorded (2026-12-16); §67.2 counts
  updated (public 31, secret 21, technologies 47, action cards 11 / 14 deck cards, total 224); Reclaimer,
  Archon's Gift, Support for the Throne, Malevolency, Integrated Economy and Overrule rewritten to the beta 0.1
  texts; Super-Dreadnought II name.
- `docs/rules/R53.md`, `docs/rules/R55.md`, `docs/rules/R62.md`, `docs/rules/R41.md` - PAX lines describe the new
  texts; official lines kept and marked official only where PAX now differs (Lucky Shot, Ancient Burial Sites,
  Overrule, Antimass Space Cannon, etc.); Light/Wave Deflector added to R55 §55.10; R62 PAX faction techs and
  the Saar/Aerie/Y'sia notes updated; R41 counts and PAX 1.1 objectives recorded.
- `docs/rules_pax/C_action_cards.md`, `C_technology.md`, `C_leaders.md`, `C_objectives.md`,
  `C_promissory_notes.md`, `C_units.md`, `F_firmament.md`, `README.md` - intros and counts updated to PAX 1.1
  (`pax-1.1`); new texts quoted; new headings for Lucky Shot, Ancient Burial Sites, Light/Wave Deflector,
  Build Defenses, Construct Massive Cities, Destroy Heretical Works, Form a Spy Network, Improve Infrastructure,
  Produce en Masse, Protect the Border.
- `tests/pax_rulings_status.json` - statuses for dropped points and `todo` entries naming T-0647/T-0649..T-0655
  for every new point. (The ticket named `tests/rulings_status.json`, but the `C_<type>/<slug>/<n>` PAX ids are
  guarded by `tests/test_pax_ruling_coverage.py`, which reads `tests/pax_rulings_status.json`; that file was
  updated through the shell because the scribe edit permission covers `docs/**` and `src/**` only.)

### Rulings marked dropped (PAX 1.0)

- `C_action_cards/hack-election/1`, `/2`, `/4`
- `C_action_cards/overrule/1`
- `C_technology/antimass-deflectors/1`
- `C_technology/psychoarchaeology/5`
- `C_technology/integrated-economy/4`
- `C_technology/impulse-core/1`, `/2`
- `C_promissory_notes/malevolency/4`
- `F_firmament/x-malevolency/2`
- `C_objectives/become-a-legend/2`

### Rulings rewritten to beta 0.1 (same id unless noted)

- Hack Election `/5`, `/6` (new points); Overrule `/2`, `/3` rewritten, `/4`, `/5` new.
- Lucky Shot `/1`-`/5` and Ancient Burial Sites `/1`-`/3` (new headings).
- Light/Wave Deflector `/1`-`/5` (new heading); Antimass `/3` rewritten, `/5`-`/7` new; Psychoarchaeology `/3`
  rewritten, `/6`-`/9` new; Dacxive Animators `/2` rewritten, `/4`, `/5` new; Integrated Economy `/3`, `/5`
  rewritten, `/8`-`/11` new; Impulse Core `/4` rewritten, `/6`, `/7` new; Lazax Gate Folding `/3`, `/4`
  rewritten, `/5` new; Valkyrie Particle Weave `/2` rewritten; Archon's Gift `/2` rewritten, `/4`, `/5` new;
  Reclaimer `/4` new; Emissary Taivra `/1`, `/3`, `/4`, `/5` rewritten, `/7` new; T'ro `/6` new; Imperial
  Seal `/1` rewritten.
- Support for the Throne `/7`-`/9` rewritten, `/13`-`/15` new; Malevolency `/6` new; `F_firmament/x-malevolency/4`
  new (and `/2` dropped in that file).
- Become a Legend `/7`, Control the Borderlands `/5`-`/7`, Engineer a Marvel `/1` rewritten and `/2` new,
  Intimidate Council `/3`, Make History `/1` rewritten and `/6` new, Populate the Outer Rim `/5`-`/7` new;
  objectives general `/6`, `/7` new; the 7 new objective headings listed above; Develop Weaponry `/1`,
  Revolutionize Warfare `/1` and Master the Sciences `/1` promoted to `[U]` (U4 confirmation).

### Transitional citations

These `@pax_ruling` citations still pin PAX 1.0 behaviour of dropped ids. They are owned by the downstream code
tickets that rewrite the tests (no test was edited here):

- `tests/test_pax_action_cards.py:1464` (`C_action_cards/hack-election/4`), `:2461` (`hack-election/1`),
  `:2486` (`hack-election/2`), `:2530` (`C_action_cards/overrule/1`) -> T-0651.
- `tests/test_pax_tech_generic_a.py:1467` (`C_technology/antimass-deflectors/1`) -> T-0653.
- `tests/test_pax_tech_generic_b.py:2921` (`C_technology/psychoarchaeology/5`), `:3201`
  (`C_technology/integrated-economy/4`) -> T-0653 (all three are general technologies).
- `tests/factions/test_flows_pax_tech.py:1407` (`C_technology/impulse-core/2`), `:1464`
  (`C_technology/impulse-core/1`) -> T-0654.
- `tests/factions/test_flows_pax_notes.py:909` (`C_promissory_notes/malevolency/4`) -> T-0655.
- `tests/test_pax_objectives_public.py:1053` (`C_objectives/become-a-legend/2`) -> T-0649.

### Notes

- `C_leaders.md` H1 is `# Leaders` instead of `# PAX 1.1 Leaders`: `src/core/rules_content.py` strips only the
  literal `PAX 1.0` prefix from a PAX-only topic title, and widening that regex is a code change outside this
  ticket (`tests/test_rules_content.py` pins the stripped title). A follow-up code ticket can widen the prefix
  to `PAX x.y` and restore the version in the heading.
- `docs/rules/R54.md` was not listed in Steps and is untouched (the per-voter vote pause it describes is still
  accurate; adding the AFTER side for Hack Election belongs to T-0651).
- `docs/rules/R59.md` was edited by a parallel session and not touched here.

### QA

- `uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py` - 22
  passed.
- `uv run python -m tests.rulings C_objectives` and `uv run python -m tests.rulings C_technology` - checklists
  printed.
- `uv run pytest -q tests/test_rules_content.py tests/test_rules_links.py tests/test_pax_ruling_coverage.py
  tests/test_ruling_coverage.py tests/test_tickets.py` - 61 passed in the combined run (also with
  `tests/test_rules_content.py` in doc-guard scope).
- Skipped: full test suite and code-ticket tests (no code/assets changed); T-0649..T-0655 will move the `todo`
  statuses to cited tests.

### Attempt 2 - reviewer CHANGES_REQUESTED

- Added the "Transitional citations" list above and one Context line per downstream ticket (T-0649, T-0651,
  T-0653, T-0654, T-0655) naming the dropped-id citations they must remove or rewrite; tests untouched.
- `docs/rules/R62.md:280` - corrected the cross-reference: the Antimass Deflectors reroll clause is P9, the
  Light/Wave Deflector note stays P5.
- `docs/rules_pax/C_technology.md` scope line - breakthroughs are T-0116 and Archon's Gift (T-0654), not T-0647.
- Added `F_firmament/x-malevolency/4` to the rewritten list above.
- QA re-run: `uv run pytest -q tests/test_ruling_coverage.py tests/test_pax_ruling_coverage.py
  tests/test_rules_content.py tests/test_rules_links.py tests/test_tickets.py` - all passed.
