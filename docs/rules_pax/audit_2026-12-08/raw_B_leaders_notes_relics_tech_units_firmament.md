# PAX rulings audit — what the card text does not settle

Scope: every `[B]`, `[C]` and `[C?]` point in the six files (368 points) plus the three `⚠️ ASSUMPTION` bullets. `[A]` and `[U]` points are out of scope. Point ids are the ones `tests/test_pax_ruling_coverage.py` derives (`parse_corpus()`, ids verified against the parser output). Card fragments are quoted from `assets/` at the cited line; the ruling lines are the `docs/rules_pax` lines the parser reports.

I dropped several early suspicions after checking the cited tirules source — they are grounded, not uncertain: `C_leaders/i48s/4` and `C_leaders/darktalon-treilla/3` are the two branches of `docs/rules_tirules/R_command_tokens.md:15-16` ("gain" vs "place from reinforcements"), `C_relics/tyrant-s-lament/14` is `docs/rules_tirules/R_deploy.md:14-18`, `C_technology/duranium-armor/5` is `C_technology.md#Duranium Armor` ("once during each round of combat, at the end of the Assign Hits substep"), `C_promissory_notes/support-for-the-throne/12` is `R_abilities.md:74`.

## C_leaders.md

| Point (file:line) | Card | Decision the point makes | Card-text fragment | Alternative reading | H/L |
|---|---|---|---|---|---|
| `C_leaders/i48s/2` (43) | I48S — `assets/data/leaders/black_spectrum.json:137` | The 2 removed infantry must both come from one area | "remove 2 of their infantry in the active system" | One from a planet and one from the space area: both are "in the active system" | L |
| `C_leaders/2ram/2` (57) | 2RAM — `…black_spectrum.json:149` | The clause defeats a bombardment ban and a unit whose abilities are shut off (Entropic Scar, Quietus) | "Game effects cannot prevent you from using BOMBARDMENT." | Quietus *removes* the ability (`docs/rules_tirules/F_rebellion.md:45`, `R_abilities.md:78`), so nothing is "prevented" and the clause adds nothing; two "cannot" statements collide | L |
| `C_leaders/darktalon-treilla/1` (161) | Darktalon Treilla — `…:76` | Purged when the action resolves, limit lifted to the end of the round | "At the end of that game round, gain 2 command tokens and purge this card." | The card sits in play and is purged at the end of the round, as printed (`R_leaders.md` "A hero is purged after its abilities are resolved" is general, but PAX puts card text first) | L |
| `C_leaders/darktalon-treilla/2` (164) | same | 2 tokens are gained (and can be pooled) **before** the fleet limit returns | "At the end of that game round, gain 2 command tokens and purge this card." | The purge/limit check happens first and excess ships are removed before the tokens exist | L |
| `C_leaders/ggrocuto-rinn/4` (198) | Ggrocuto Rinn — `…:16` | Removal only from a **planet** in the adjacent system | "remove 1 of any player's ground force from a system adjacent to that planet" | A ground force in that system's space area is also "from a system adjacent to that planet" | L |
| `C_leaders/elder-qanoj/2` (210) | Elder Qanoj — `…:248` | Only a ground force moves, not any unit | "move 1 of your units on that planet into coexistence" | The card says "units", so a structure on the planet could move (the narrowing is a `[U]` at line 216, not card text) | L |
| `C_leaders/elder-qanoj/3` (213) | same | The destination must already hold another player's ground forces | "into coexistence on a planet in an adjacent system" | Move onto an empty planet; the card sets no condition on the destination | L |
| `C_leaders/sai-seravus/6` (255) | Sai Seravus — `…:125` | A ship with no capacity still triggers; the fighters need capacity elsewhere | "For each non-fighter ship that moved through 1 or more wormholes … place 1 fighter … with that ship" | The carried official text places one fighter "for each ship **with capacity**" (`F_creuss.md#Sai Seravus`), and "with that ship" implies capacity on that ship | L |
| `C_leaders/sai-seravus/7` (258) | same | The allow/deny permission lasts that tactical action | "unless you allow it" | The card fixes no duration, so the permission could be permanent or per move | L |
| `C_leaders/s-ula-mentarion/3` (286) | S'ula Mentarion — `…:173` | Each piece is taken only if the opponent has one | "give you 1 promissory note and 1 action card from their hand, if able" | "if able" qualifies the whole give: a note without an action card fails entirely | L |
| `C_leaders/ipswitch-loose-cannon/6` (308) | Ipswitch — `…:185` | A retreat is **not** an ability that moves ships | "Your opponent cannot resolve abilities that would move ships during this combat." | A retreat moves ships and is resolved as an ability, so it is banned — this is the ability's main defensive use | **H** |
| `C_leaders/magmus/4` (323) | Magmus — `…:89` | A Prototype-War-Sun-created supernova counts for capacity | "for each supernova that contains your units" | That system is a supernova only "as if" for the PWS effect (`…black_spectrum.json:173`), so Magmus should not see it | L |
| `C_leaders/rickar-rickani/2` (334) | Rickar Rickani — `…:236` | The flagship clause does not add to the location +2 | "Apply +2 … against a player holding the custodians token … Apply +2 … in the Mecatol Rex system, your home system …" | Two separate clauses, so +4 for a flagship fighting that player in such a system; the carried "one +2 per system" ruling is about location conditions only | L |
| `C_leaders/mathis-mathinus/1` (346) | Mathis Mathinus — `…:223` | The primary performed through the hero opens **no** secondary window | "You may purge this card to perform the primary ability of that strategy card." | The secondary follows any primary being performed (`R_strategic_action.md:8`), so other players get their window | **H** |
| `C_leaders/t-ro/3` (365) | T'ro — `…:211` | With 0 fleet tokens the player removes nothing and still clears the token | "remove a number of infantry … equal to the number of tokens in their fleet pool, to remove their command token" | The trade needs at least 1 infantry; with 0 the alternative cannot be used | L |
| `C_leaders/sh-val-harbinger/4` (382) | Sh'val — `…:198` | The defender assigns the hits at once, SUSTAIN DAMAGE included | "For each ship removed, produce 1 hit to the defender's ground forces." | The hits wait for the invasion's normal Assign Hits step (or are assigned per planet) | L |
| `C_leaders/sh-val-harbinger/6` (387) | same | The hits may be spread over ground forces on several planets | same fragment | Hits go to the invaded planet's ground forces, as hits in an invasion normally do | L |
| ⚠️ `C_leaders.md:390` (assumption, no id) | Sh'val | The N'orr player picks which opponent is "the defender" when two have ground forces | "produce 1 hit to the defender's ground forces" | The active player is the only attacker, so "defender" could mean every other player in the system (hits each), or the planet owner | L |

**C_leaders: 44 SAFE / 17 UNCERTAIN (+1 assumption bullet)**

## C_promissory_notes.md

| Point (file:line) | Card | Decision the point makes | Card-text fragment | Alternative reading | H/L |
|---|---|---|---|---|---|
| `political-secret/3` (40) | Political Secret — `assets/data/promissory_notes/absol.json:3` | With two givers the cap is 3 planets **each** | "You may exhaust up to 3 of the <color> player's planets" | 3 exhausted planets in total, since each card limits the same vote | L |
| `political-secret/6` (46) | same | Abstaining spends the note | "When you cast votes:" | Abstaining is not casting votes (`docs/rules_pax/SOURCE_absol_faq.md:43-45`), so the note is unused and can be played on a later agenda | L |
| `creuss-iff/7` (116) | Creuss Iff — `…black_spectrum.json:21` | A Creuss wormhole **token** counts as a wormhole | "systems that contain a non-delta wormhole" | Only printed wormholes; a token is a separate component that can be moved or discarded (`R_entropic_scars.md:19-22`) | L |
| `gift-of-prescience/5` (146) | Gift of Prescience — `…:94` | A note received mid-action-phase places the "0" at once | "At the end of the strategy phase, or after the turn of the highest-initiative player during the action phase" | The trigger has already passed this round, so the placement waits | L |
| `gift-of-prescience/8` (152) | same | The token moves even if the Naalu placed it this round | "place the Naalu '0' token on your strategy card" | The Naalu's Telepathic placement already used the single token this round, so the holder's placement fails | L |
| `military-support/2` (172) | Military Support — `…:39` | The primary clause is tied to the strategy-card **declaration** window | "When the Sol player performs the primary or secondary ability of a strategy card" | The primary is performed on the Sol player's strategic action, not at declaration; the window name comes from `docs/rules/R67.md:544`, not the card | L |
| `military-support/5` (178) | same | With no controlled planet the note cannot be played | "on any planet you control" | Play it and resolve nothing (as `political-favor/6` and `trade-convoys/6` allow) | L |
| `political-favor/4` (189) | Political Favor — `…:66` | The produced ship must be outside the active system | "produce 1 ship in any system that contains 1 or more of your space docks" | "any system" includes the active system | L |
| `political-favor/6` (193) | same | The note may be played with no space dock | "If your prediction is correct, you may produce 1 ship" | No legal target ⇒ cannot play it at all (`military-support/5`, `promise-of-protection/6` say the opposite for their cards) | L |
| `promise-of-protection/4` (206) | Promise of Protection — `…:75` | The **holder** names the Mentak ship removed | "The Mentak player must remove 1 of their cruisers or destroyers" | The Mentak player picks which of their own ships dies | L |
| `promise-of-protection/6` (210) | same | Cannot be played with no cruiser/destroyer on the board | "The Mentak player must remove 1 of their cruisers or destroyers from the game board" | The played note simply fails; same doctrine conflict as `military-support/5` | L |
| `ragh-s-call/1` (217) | Ragh's Call — `…:85` | The clause reads the Saar player's control **before** the gain | "a planet other than Mecatol Rex that is not controlled by the Saar player" | Present tense: when the trigger fires the planet is already yours, so it always qualifies — including planets taken **from** the Saar player | **H** |
| `ragh-s-call/3` (221) | same | The destination must pass structure-placement checks (one dock, no station/DMZ) | "Remove 1 of your space docks from the game board and place it on that planet." | The card just places the dock; the extra checks can block a move the card allows (they come from `R67.md:561-563`) | **H** |
| `spy-net/4` (234) | Spy Net — `…:57` | The Yssaril needs at least 2 action cards | "shows you 2 action cards from their hand" | Show what they have (1) and let the holder take it | L |
| `spy-net/7` (240) | same | Two copies of one action card count as two cards | "shows you 2 action cards" | Two copies of one card are one card for the show | L |
| `strike-wing-ambuscade/3` (251) | Strike Wing Ambuscade — `…:104` | The die is allowed when the engine knows no target controller | "against units not controlled by the Argent player" | With no known controller the condition cannot be shown, so the die is refused | L |
| `trade-convoys/4` (277) | Trade Convoys — `…:123` | The reduction ends with that production (end of the tactical action, or card-production finish) | "When 1 or more of your units use PRODUCTION:" | The reduction lasts the whole production step, including a later order | L |
| `trade-convoys/5` (279) | same | If nothing is produced, the action end clears it | same fragment | The effect never starts, so nothing to clear | L |
| `trade-convoys/6` (281) | same | A 0 reduction is a legal play | "reduce … by up to 3, to a minimum of 0" | A play with no effect is not allowed — the opposite of this point, as `military-support/5` rules | L |

**C_promissory_notes: 59 SAFE / 19 UNCERTAIN**

## C_relics.md

| Point (file:line) | Card | Decision the point makes | Card-text fragment | Alternative reading | H/L |
|---|---|---|---|---|---|
| `jr-xs455-o/3` (56) | JR-XS455-0 — `assets/data/relics/absol.json:21` | The placed structure cannot be the Plenary Orbital | "The player that controls that planet may place a structure on that planet." | The Plenary is a structure sitting in its owner's reinforcements (`SOURCE_absol_faq.md:69-72`), so "place a structure" can place it | L |
| `quantumcore/1` (157) | Quantumcore — `relics/absol.json:65` | When Siphon moves the card, the taker gains the technology again | "Gain the following technology immediately" | The technology is gained once when the relic is first taken; moving the card does not re-run that clause | L |
| `quantumcore/4` (163) | same | Ground forces returned to the space area cannot be committed again in the same invasion | "return the committed units to the space area" | They are in the space area during the invasion and can be committed again | L |
| `the-crown-of-emphidia/5` (234) | Crown of Emphidia — `relics/absol.json:129` | The relic's own explore can produce the Tomb and the purge in the same round | "explore 1 planet you control in the active system" + "At the start of the status phase, if you control the Tomb of Emphidia" | The Tomb only attaches after the explore resolves, so the purge is a later round | L |
| `the-crown-of-thalnos/4` (247) | Crown of Thalnos — `relics/absol.json:138` | The opponent's 1-4 hits are hits produced during space combat, so Shields Holding cancels them | "For each result of 1-4, your opponent produces 1 additional hit." | These are card-made hits, not hits produced by units, so Shields Holding does not apply | L |
| `tyrant-s-lament/2` (289) | Tyrant's Lament — `assets/data/units/absol.json:18-29` | "Not affected by action cards" covers targeting, card-made hits and card-driven eligibility | "This unit is not affected by action cards" | Only effects applied to the unit are blocked, so a card that changes which units are eligible (Waylay) still works. Every other `[C]` in this section (lines 291-341) rests on this one reading | **H** |

**C_relics: 62 SAFE / 6 UNCERTAIN**

## C_technology.md

| Point (file:line) | Card | Decision the point makes | Card-text fragment | Alternative reading | H/L |
|---|---|---|---|---|---|
| `magen-defense-grid/2` (84) | Magen Defense Grid — `assets/data/technologies/black_spectrum.json:166` | The PLANETARY SHIELD hits are assigned by the **hit owner** in the normal Assign Hits step | "produce 1 hit and assign it to 1 of your opponent's ground forces" | The card's owner picks the ground force — which is what this same file says two points later (line 88, from `C_technology.md#Magen Defense Grid ΩΩ`: "The player … chooses which ground force the hit is assigned to") | **H** |
| `sarween-tools/4` (99) | Sarween Tools — `…:3` | A strategy-card production grant can use the exhaust; a free card grant cannot | "when a space dock in your home system uses PRODUCTION" | Any use of a dock's PRODUCTION counts, or only the tactical action's Production step | L |
| `sarween-tools/5` (101) | same | The exhaust is charged once for each PRODUCTION use | "you may exhaust this card to reduce the combined cost … by 1" | Once per production step / per turn | L |
| `assault-cannon/6` (131) | Assault Cannon — `…:202` | "Roll twice" doubles every die, bonus dice included | "your units of that type roll twice" | The unit makes its normal roll twice (two rolls), rather than rolling double dice once | **H** |
| `gravity-drive/3` (140) | Gravity Drive — `…:130` | The condition is met by a ship that **started** in, or **ended** in, such a system | "if any ship moved through or out of a system containing a gravity rift, a supernova, or a wormhole" | Only through/out of counts, so a ship that moves into a wormhole system and stops does not ready the card | L |
| `transit-diodes/3` (149) | Transit Diodes — `…:190` | The combat planet is never a legal destination ("one other planet") | "place them on 1 planet you control that contains a structure" | Place them back on the combat planet (it is a planet you control with a structure) | L |
| `scanlink-drone-network/2` (160) | Scanlink — `…:84` | The extra card comes from the same deck as the planet's first card | "draw 1 additional card; choose 1 to resolve and discard the rest" | Nothing says which deck the extra card is drawn from | L |
| `scanlink-drone-network/3` (162) | same | No exhaust is charged when another permit already allows the extra draw | "you may exhaust this card to draw 1 additional card" | Each permit is separate, so the exhaust is still paid for using this one | L |
| `psychoarchaeology/5` (177) | Psychoarchaeology — `…:73` | The ability is offered even when the technology is already readied | "you may exhaust this card and a planet … to ready 1 technology you own" | No exhausted technology ⇒ nothing to ready ⇒ no offer | L |
| `predictive-intelligence/2` (184) | Predictive Intelligence — `…:61` | With no structure there is no offer | "cast 1 additional vote for each of your structures on the game board" | Offer the window; it casts 0 votes | L |
| `sling-relay/2` (204) | Sling Relay — `…:214` | The target system's production rules (blockade, capacity) still apply | "You may instead place that ship in an adjacent system … the cost of that ship is doubled." | The clause is a placement, not a production, so blockade and capacity do not apply | L |
| `integrated-economy/6` (223) | Integrated Economy — `…:14` | No ship may be placed in an adjacent system where another player has ships | "you may place 1 of the produced units in adjacent systems that contain your units" | The card *places* a unit in the target system; it does not produce there, so blockade does not apply | L |
| `fleet-logistics/7` (242) | Fleet Logistics — `…:142` | The ACTION never moves a fighter | "choose 1 of your ships … move that ship to an adjacent system" | A fighter is a ship and the card names no type restriction | L |
| `x-89-bacterial-weapon/2` (253) | X-89 — `…:26` | Needs the planet in the active system; a third party's destruction also counts | "After you destroy 1 or more of another player's ground forces on a planet during a tactical action" | The card names no system, so a destruction anywhere during an action counts; and a third-party kill is not "you destroy" | **H** |
| `x-89-bacterial-weapon/3` (255) | same | The second clause is offered only in a ground combat's Assign Hits step, after SUSTAIN DAMAGE | "When 1 or more of your ground forces on a planet would be destroyed, you may exhaust this card" | Any destruction (bombardment, space cannon, action card) opens it — the file itself lists this as an implementation gap at line 557 | **H** |
| `super-dreadnought-ii/4` (339) | Super Dreadnought II — `…:519` | Readying a Hyper Metabolism still costs 2 influence, or the offer does not appear | "you may spend 1 token from your strategy pool to ready 1 of your technologies" | The ready happens and Hyper Metabolism's own restriction then blocks it (no offer needed) | L |
| `advanced-carrier-ii/2` (348) | Advanced Carrier II — `…:532` | "Moves through" excludes the start and destination systems | "when it moves through at least 2 different systems containing your command tokens" | The destination system is also moved into/through | L |
| `prototype-war-sun-ii/3` (359) | Prototype War Sun II — `…:545` | A component action lasts to the end of the turn | "for the duration of that action" | The action is one component action's own effect, and a combat it starts ends it — which is exactly `C_units.md:112` | L |
| `bioplasmosis/3` (370) | Bioplasmosis — `…:237` | The ACTION uses wormhole adjacency and never places into a space area | "place them on 1 or more planets you control in the same or adjacent systems" | Adjacency is the map's printed adjacency; wormholes are not "adjacent systems" | L |
| `yin-spinner/3` (390) | Yin Spinner — `…:263` | The purpose of the payment gates the commodity use | "When you spend resources to research a technology, you may spend commodities as if they were resources." | The clause converts commodities for that payment only; no separate gate is stated | L |
| `impulse-core/4` (403) | Impulse Core — `…:302` | The infantry are **free** and placed on one controlled planet | "you may produce a number of infantry in your home system, up to the number of your ships destroyed" | "Produce" normally means paying the cost (`R_production.md:8-20`), and "in your home system" could include its space area | **H** |
| `l4-disruptors/1` (419) | L4 Disruptors — `…:289` | Only trade goods paid as a cost count; a gift and commodities-as-goods do not | "After you spend 2 or more trade goods, gain 1 trade good." | Any spending of 2 trade goods, a gift included, triggers it | L |
| `l4-disruptors/2` (421) | same | Two spends of 1 trade good do not trigger | same fragment | The total spent in one window is summed | L |
| `inheritance-systems/4` (432) | Inheritance Systems — `…:315` | Unit upgrades are excluded, and the technology is copied | "gain 1 non-faction technology owned by that player" | A unit upgrade is a non-faction technology (`R_technology.md`), so it can be taken | L |
| `inheritance-systems/5` (434) | same | The ability reads the previous controller at the Planet Control Gained window | "After an invasion in which you gained control of a planet that contains 1 or more structures of another player" | The card only says whose structures are on the planet; that is also true after the invasion resolves | L |
| `hegemonic-trade-policy/2` (470) | Hegemonic Trade Policy — `…:406` | The swap lasts the tactical action (or the turn) | "you may swap the influence and resource values of 1 planet you control during this use of PRODUCTION" | The swap applies to that one production order only | L |
| `valkyrie-particle-weave/2` (477) | Valkyrie Particle Weave — `…:367` | Destinations are planets in the active system; the card is not exhausted; mentions "the rift roll" | "commit 1 ground force from each planet in the active system and each planet in adjacent systems" | The card says where the forces **come from**, not where they go, and "the rift roll" has no source in this card (it belongs to G'hom Sek'kus) | **H** |
| `magmus-reactor/2` (484) | Magmus Reactor — `…:380` | The commodity clause is offered once per action | "After you place 1 or more units in a system that contains or is adjacent to a supernova, you may gain 1 commodity." | Once per placement | L |
| `aerie-hololattice/3` (510) | Aerie Hololattice — `…:419` | The allow/deny is an offer to the named player lasting the tactical action | "unless you allow it" | A standing permission with no window | L |
| `aerie-hololattice/5` (514) | same | The granted PRODUCTION 1 is usable while the planet is exhausted | "Each planet that contains 1 or more of your structures gains the PRODUCTION 1 ability as if it were a unit." | The planet must be ready to use an ability granted to it | L |
| ⚠️ `C_technology.md:225` (assumption, no id) | Integrated Economy | A ground force placed in an adjacent system goes onto a controlled planet there | "you may place 1 of the produced units in adjacent systems that contain your units" | The card names only the system; the unit could go to the space area, or the placement could be illegal with no controlled planet | L |

**C_technology: 65 SAFE / 30 UNCERTAIN (+1 assumption bullet)**

## C_units.md

| Point (file:line) | Card | Decision the point makes | Card-text fragment | Alternative reading | H/L |
|---|---|---|---|---|---|
| `super-dreadnought-ii/2` (80) | Super Dreadnought II — `assets/data/units/black_spectrum.json:128` | A planet counts only if it was taken from another player | "if the number of planets you gained" | Gaining control of an unoccupied planet (ground forces destroyed first) also counts | L |
| `super-dreadnought-ii/3` (82) | same | At least one planet must have been gained | "if the number of planets you gained is equal to or greater than the number of your dreadnoughts in this system" | 0 gained satisfies the comparison, or the clause simply cannot trigger | L |
| `super-dreadnought-ii/5` (86) | same | The ability resolves once per invasion even with several Super Dreadnought II | "you may spend 1 token from your strategy pool to ready 1 of your technologies" | Each unit is its own object with the ability (`R_abilities.md:67`), so each may trigger | **H** |
| `advanced-carrier-ii/1` (91) | Advanced Carrier II — `…:151` | "Moves through" means intermediate systems only | "when it moves through at least 2 different systems containing your command tokens" | The destination system counts as moved through | L |
| `prototype-war-sun-ii/5` (110) | Prototype War Sun II — `…:173` | The chosen system must not already be a supernova | "treat 1 system other than the Mecatol Rex system that contains your flagship as if it were a supernova" | A real supernova can be chosen; the card excludes only Mecatol Rex | L |
| `prototype-war-sun-ii/6` (112) | same | The effect ends with a combat the component action started (explicit ASSUMPTION) | "for the duration of that action" | The action runs to the end of the turn — as `C_technology.md:359` states | **H** |
| `letani-behemoth/2` (140) | Letani Behemoth — `…:232` | The ban covers every producer that *counts as* a space dock | "This unit cannot be produced by Space Docks." | Only units whose own type is space dock; the Plenary, which only counts as one, could produce it | L |
| `moll-terminus/2` (155) | Moll Terminus — `…:215` | A Moll in the space area also denies, on every planet of the system | "Other players' ground forces in this system cannot use SUSTAIN DAMAGE." | The ability works only from its planet and only there | L |
| `moll-terminus/3` (157) | same | Each qualifying planet gives its own 2 trade goods | "After an invasion in which you destroy 1 or more structures on this planet, gain 2 trade goods." | One gain per invasion, however many planets qualify | L |
| `moyin-s-ashes/6` (180) | Moyin's Ashes — `…:198` | The 1-influence cut also covers the DEPLOY replacement's extra influence | "you spend 1 less influence" + "spend 1 additional influence" / "2 additional influence" | The cut applies only to the base INDOCTRINATION cost | L |
| `reclaimer/2` (187) | Reclaimer — `…:285` | Each Reclaimer mech makes its own infantry choice | "you may place 1 PDS or 1 space dock … you may instead place 1 infantry" | One choice for the player, whatever the number of mechs | L |
| `valkyrie-exoskeleton/4` (200) | Valkyrie Exoskeleton — `…:251` | The exemption closes with the invasion step or the production step and needs the owner's ships | "After space combat, if you have ships in this system, this unit does not count against your ships' capacity, but does after invasion." | "After invasion" is the end of the whole tactical action | L |
| `valkyrie-exoskeleton/5` (202) | same | A Valkyrie destroyed outside a hit assignment produces no hit | "After this unit uses SUSTAIN DAMAGE or is destroyed during Ground Combat, it produces 1 hit." | Any destruction during ground combat produces the hit; the card names no assignment window | **H** |

**C_units: 21 SAFE / 13 UNCERTAIN**

## F_firmament.md

| Point (file:line) | Card | Decision the point makes | Card-text fragment | Alternative reading | H/L |
|---|---|---|---|---|---|
| `plot-cards/5` (23) | all five plots — `assets/data/genericcards/black_spectrum_firmament_plots.json:3,11,19,27` + Marionettes — `assets/data/abilities/te_abilities.json:124` | Every reveal clause resolves once for **each** puppeted player | "capture each unit on a non-home planet controlled by the puppeted player" + "The player or players whose control tokens are on each plot card are the puppeted players for that plot." | The clause resolves once and the Obsidian picks one puppeted player, since the cards say "the puppeted player" (singular) | **H** |
| `assail/2` (32) | Assail — `…:11` | The puppeted player picks which individual ships die | "The puppeted player destroys half of their ships of that type, rounded up." | The player who chooses the type also chooses the individual ships | L |
| `enervate/4` (45) | Enervate — `…:19` | Several puppeted players' strategic actions resolve one at a time in token order, the next after the previous secondary window closes (explicit ASSUMPTION, T-0201) | "Then, each other player may resolve its secondary ability." | All reveal clauses resolve in one batch, or the Obsidian chooses the order | **H** |
| `seethe/1` (72) | Seethe — `…:3` | Structures are not captured and stay on the planet | "capture each unit on a non-home planet controlled by the puppeted player." | "Each unit" includes structures (a structure is a unit, `R_structures.md`), so the PDS or dock is captured too | L |
| `o-plots-within-plots/5` (95) | Plots Within Plots — `te_abilities.json:89` | A foreign secret scored this way counts as **scored** | "You can score secret objectives already scored by other players … this does not count against your secret objective limit" | No victory point and no limit use ⇒ not "scored" for effects that count scored secrets | L |
| `x-marionettes/2` (121) | Marionettes — `te_abilities.json:124` | Only a **revealed** plot has puppeted players | "The player or players whose control tokens are on each plot card are the puppeted players for that plot." | The permanent effect has no reveal condition, so a facedown plot with a token also makes its holder puppeted — which `x-the-reaping/3` assumes | **H** |
| `o-viper-ex23/3` (230) | Viper EX-23 — `assets/data/units/black_spectrum.json:394` | Any player's home system counts as home, eliminated players included | "a non-home planet controlled by another player" | "Home" means the Firmament's own home system, or only live players' homes | L |
| `o-the-sowing/2` (248) | The Sowing — `assets/data/breakthroughs/black_spectrum.json:3` | A shared secret counts once | "for each secret objective you have scored that another player has also scored" | Count per other player, so a secret shared with two players gives two trade goods | L |
| `o-the-sowing/3` (250) | same | A foreign secret scored through Plots Within Plots counts | same fragment | The clause means your own scored secret objectives | L |
| `o-myru-vos/3` (190) | Myru Vos — `assets/data/leaders/te_leaders.json:241` | The engine shields a ship **type**, not the ships that moved | "SPACE CANNON cannot be used against those ships." | Only the individual ships that moved are protected; identical ships of the same type stay shootable | **H** |
| `x-the-reaping/3` (259) | The Reaping — `breakthroughs/black_spectrum.json:3` | Tokens on facedown plots also count | "for each control token of that player on a plot card" | A facedown plot has no puppeted player (`x-marionettes/2`), so those tokens would not count | L |

**F_firmament: 21 SAFE / 11 UNCERTAIN**

## Conflicts between the corpus, the card text and the R section

1. **`C_technology/magen-defense-grid/2` contradicts its own section.** Line 84 says the hit owner assigns; line 88 (carrying `docs/rules_tirules/C_technology.md#Magen Defense Grid ΩΩ`) says the Magen owner picks. The PAX card says the same as line 88: "produce 1 hit and assign it to 1 of your opponent's ground forces" (`assets/data/technologies/black_spectrum.json:166`).
2. **`C_technology/prototype-war-sun-ii/3` vs `C_units/prototype-war-sun-ii/6`.** Line 359: "A component action lasts to the end of the turn." Line 112: the effect expires with the combat a component action started. Those cannot both hold.
3. **`C_technology/x-89-bacterial-weapon/3` describes the engine, not the card, and the file says so.** Line 255 limits the clause to a ground-combat Assign Hits step; line 557 lists that as an implementation gap against "When 1 or more of your ground forces on a planet would be destroyed" (`…black_spectrum.json:26`). A point that records a known gap should not be a ruling.
4. **`C_promissory_notes/ragh-s-call/1` follows R67, not the card.** `docs/rules/R67.md:559` reads "that **was** not controlled by the Saar player"; the PAX card reads "that **is** not controlled" (`assets/data/promissory_notes/black_spectrum.json:85`). R67 is our summary, so the card is the source of truth here.
5. **`C_leaders/darktalon-treilla/1` moves the purge earlier than the card.** Card: "At the end of that game round, gain 2 command tokens and purge this card" (`assets/data/leaders/black_spectrum.json:76`). `R_leaders.md` ("A hero is purged after its abilities are resolved") is the general rule; PAX's own authority order puts card text first (`docs/rules_pax/C_leaders.md:4-5`).
6. **`F_firmament/x-marionettes/2` vs `F_firmament/x-the-reaping/3`.** Line 121 says a facedown plot has no puppeted players; line 259 counts tokens on facedown plots anyway.
7. **Opposite doctrine on "no legal target".** `military-support/5` and `promise-of-protection/6` refuse the play; `political-favor/6` and `trade-convoys/6` allow a play that resolves nothing.
8. **`C_technology/valkyrie-particle-weave/2` reuses text from another ability.** "With the rift roll" belongs to G'hom Sek'kus, not to Valkyrie Particle Weave (`assets/data/technologies/black_spectrum.json:367`).

## No source at all — `⚠️ ASSUMPTION`

- `docs/rules_pax/C_leaders.md:390` — Sh'val: who is "the defender" when two other players have ground forces. `docs/rules_tirules/F_norr.md#Sh'val, Harbinger — Tekklar Conditioning (Hero)` says nothing about it. Needs a user answer.
- `docs/rules_pax/C_technology.md:225` — Integrated Economy: where a ground force goes in the adjacent system. The ticket itself marks the user decision pending.
- `docs/rules_pax/F_firmament.md:45` — `enervate/4`: the order of several puppeted players' strategic actions (T-0201). It is a `[C?]`, so it is not in force; the implementation gap repeats it at line 270.

These three are the only bullets with no card, tirules or Absol-FAQ answer behind them. Everything else in the six files resolves to a `src` that the guard checks, though for many [C] points that `src` is a ticket, i.e. our own earlier decision, not a source outside the corpus.

## Counts

| File | SAFE | UNCERTAIN (of which H) | in scope |
|---|---|---|---|
| `C_leaders.md` | 44 | 17 (2 H) + 1 assumption | 61 + 1 |
| `C_promissory_notes.md` | 59 | 19 (2 H) | 78 |
| `C_relics.md` | 62 | 6 (1 H) | 68 |
| `C_technology.md` | 65 | 30 (7 H) + 1 assumption | 95 + 1 |
| `C_units.md` | 21 | 13 (4 H) | 34 |
| `F_firmament.md` | 21 | 11 (5 H) | 32 |
| **Total** | **272** | **96 (21 H)** + 2 assumption bullets | 368 |

Nothing was edited.