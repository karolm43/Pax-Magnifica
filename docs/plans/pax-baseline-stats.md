# PAX baseline: how the official cards PAX replaces perform in real games

Date: 2026-12-05. Source: AsyncTI4 export `data.local/asyncti4/statistics.json` (27 524 games, final state
only). Input for the PAX strength scan in [[pax-balans-plan]] §5, handoff step 0. **This is a baseline, not a
verdict on any PAX card.**

## Method

**Subset.** Completed games only, Prophecy of Kings, `Thunder's Edge` in the game modes, only the standard
setup (`Normal` and/or `TIGL`, no `No Support Swap`/`Hidden Agenda`/other variant rulesets), not Absol, Discordant
Stars, Franken or Homebrew, exactly 6 players, 10 VP, exactly one winner. That gives **4930 games, 29 580
player-games, 4930 winners** — the same subset as [[pax-balans-plan]] §2. Baseline win rate is 1/6 =
**16.7 %**.

**Which cards.** The PAX selection is `assets/config/pax.json`; the official counterpart of each selected entry
is its `homebrewReplacesID` (or the `replaces` map in that file). **B** = the replacement is a Black Spectrum
card, **A** = Absol. Official cards PAX keeps as **O** are not listed.

**Columns.** `Available` = player-games in which the card could be in play; `Owners` = players who ended with it
(n) — for objectives, players who scored it; `Own %` = owners / available; `Win %` = how often those owners won;
`Δ` = `Win %` − 16.7 (percentage points). Rows with n < 100 would be marked low-sample; the smallest n here is
105, so none are.

**Definitions per type.**
- *Technologies*: general techs — available to every player; faction techs — available to players of that faction
  only. Ownership is inflated by starting technologies (see caveats).
- *Public objectives*: available = 6 × games in which the export lists the objective among the revealed public
  objectives; owner = ended the game with it scored. The export has no reveal timestamps, so a late-revealed
  objective had fewer chances to be scored and looks harder.
- *Secret objectives*: a secret is only recorded once scored, so available = every player and `Own %` = the share
  of all players who scored it. Secrets held but never scored are invisible.
- *Relics*: available = every player; owner = still had it at the end. Which relic a player draws is mostly luck.

**Caveats.** Correlation, not causation: winners have more technologies, objectives and relics than losers, so
every row is biased upward by "the winner has more of everything". Faction starting technologies inflate
ownership (Advanced Carrier II and Prototype War Sun II are near-universal within their faction), and faction
strength confounds the win rate of faction cards. Stage II objectives and secret objectives are scored late in the
game, so their win-rate deltas mostly mean "this is what winners score", not "this card wins games".

**Cross-check.** Ownership of the three rarest technologies matches [[pax-balans-plan]] §2 exactly: Dacxive
Animators 3.8 %, Infantry II 5.0 %, Space Dock II 5.1 % (see the technologies table below).

## Black Spectrum (B)

### Technologies

| Official card | Available | Owners | Own % | Win % | Δ |
|---|---|---|---|---|---|
| Crimson Legionnaire II | 1092 | 481 | 44.0 % | 26.4 % | +9.7 |
| Fleet Logistics | 29 580 | 6662 | 22.5 % | 23.3 % | +6.6 |
| Impulse Core | 1015 | 152 | 15.0 % | 21.7 % | +5.0 |
| Transit Diodes | 29 580 | 2174 | 7.3 % | 21.5 % | +4.9 |
| Dimensional Splicer | 1005 | 354 | 35.2 % | 21.5 % | +4.8 |
| Hegemonic Trade Policy | 727 | 136 | 18.7 % | 21.3 % | +4.7 |
| Predictive Intelligence | 29 580 | 1798 | 6.1 % | 21.0 % | +4.3 |
| Infantry II | 29 580 | 1475 | 5.0 % | 19.9 % | +3.2 |
| X-89 Bacterial Weapon ΩΩ | 29 580 | 9751 | 33.0 % | 19.8 % | +3.2 |
| Sling Relay | 29 580 | 8191 | 27.7 % | 19.4 % | +2.7 |
| Advanced Carrier II | 1155 | 1084 | 93.9 % | 19.1 % | +2.4 |
| Prototype War Sun II | 1107 | 1043 | 94.2 % | 19.1 % | +2.4 |
| Magen Defense Grid ΩΩ | 29 580 | 6172 | 20.9 % | 18.4 % | +1.8 |
| Spatial Conduit Cylinder | 1055 | 191 | 18.1 % | 18.3 % | +1.7 |
| Magmus Reactor | 1107 | 513 | 46.3 % | 18.3 % | +1.7 |
| Spec Ops II | 1155 | 465 | 40.3 % | 18.3 % | +1.6 |
| Integrated Economy | 29 580 | 2416 | 8.2 % | 18.1 % | +1.5 |
| L4 Disruptors | 1067 | 105 | 9.8 % | 18.1 % | +1.4 |
| Duranium Armor | 29 580 | 3678 | 12.4 % | 17.9 % | +1.3 |
| Gravity Drive | 29 580 | 20 712 | 70.0 % | 17.9 % | +1.2 |
| Space Dock II | 29 580 | 1506 | 5.1 % | 17.8 % | +1.1 |
| Assault Cannon | 29 580 | 6018 | 20.3 % | 17.7 % | +1.0 |
| Yin Spinner | 1015 | 870 | 85.7 % | 17.5 % | +0.8 |
| Scanlink Drone Network | 29 580 | 5793 | 19.6 % | 17.5 % | +0.8 |
| Neural Motivator | 29 580 | 7290 | 24.6 % | 17.0 % | +0.3 |
| Hyper Metabolism | 29 580 | 5095 | 17.2 % | 16.6 % | −0.1 |
| Psychoarchaeology | 29 580 | 3221 | 10.9 % | 16.4 % | −0.3 |
| Antimass Deflectors | 29 580 | 13 080 | 44.2 % | 16.1 % | −0.6 |
| Graviton Laser System | 29 580 | 2011 | 6.8 % | 16.1 % | −0.6 |
| Plasma Scoring | 29 580 | 7859 | 26.6 % | 15.7 % | −1.0 |
| E-Res Siphons | 1055 | 876 | 83.0 % | 15.2 % | −1.5 |
| Dacxive Animators | 29 580 | 1124 | 3.8 % | 14.9 % | −1.7 |
| Floating Factory II | 1095 | 349 | 31.9 % | 14.9 % | −1.8 |
| Sarween Tools | 29 580 | 9439 | 31.9 % | 14.8 % | −1.8 |
| Dimensional Tear II | 1149 | 219 | 19.1 % | 14.6 % | −2.1 |
| Instinct Training | 797 | 387 | 48.6 % | 14.5 % | −2.2 |
| 4X41C "Helios" V2 | 1073 | 905 | 84.3 % | 14.4 % | −2.3 |
| Self-Assembly Routines | 29 580 | 2505 | 8.5 % | 14.3 % | −2.4 |
| Lazax Gate Folding | 727 | 124 | 17.1 % | 13.7 % | −3.0 |
| Letani Warrior II | 964 | 450 | 46.7 % | 13.6 % | −3.1 |
| Super Dreadnought II | 974 | 820 | 84.2 % | 13.4 % | −3.3 |
| Production Biomes | 989 | 175 | 17.7 % | 12.6 % | −4.1 |
| Bioplasmosis | 964 | 122 | 12.7 % | 11.5 % | −5.2 |
| Valkyrie Particle Weave | 951 | 558 | 58.7 % | 11.5 % | −5.2 |
| Inheritance Systems | 974 | 150 | 15.4 % | 11.3 % | −5.3 |
| Aerie Hololattice | 770 | 441 | 57.3 % | 7.7 % | −9.0 |

### Public objectives

| Official card | Available | Owners | Own % | Win % | Δ |
|---|---|---|---|---|---|
| Subdue the Galaxy | 1692 | 137 | 8.1 % | 59.1 % | +42.5 |
| Master the Sciences | 1734 | 205 | 11.8 % | 50.7 % | +34.1 |
| Patrol Vast Territories | 1746 | 142 | 8.1 % | 50.7 % | +34.0 |
| Reclaim Ancient Monuments | 1884 | 271 | 14.4 % | 46.1 % | +29.5 |
| Control the Borderlands | 1758 | 384 | 21.8 % | 44.5 % | +27.9 |
| Become a Legend | 1740 | 380 | 21.8 % | 44.2 % | +27.5 |
| Manipulate Galactic Law | 1854 | 502 | 27.1 % | 41.6 % | +25.0 |
| Galvanize the People | 2004 | 547 | 27.3 % | 41.5 % | +24.8 |
| Found a Golden Age | 1908 | 539 | 28.2 % | 40.4 % | +23.8 |
| Hold Vast Reserves | 1932 | 510 | 26.4 % | 40.2 % | +23.5 |
| Revolutionize Warfare | 1890 | 464 | 24.6 % | 38.6 % | +21.9 |
| Command an Armada | 1938 | 509 | 26.3 % | 37.1 % | +20.5 |
| Centralize Galactic Trade | 1848 | 446 | 24.1 % | 36.8 % | +20.1 |
| Explore Deep Space | 7320 | 3644 | 49.8 % | 22.1 % | +5.4 |
| Intimidate Council | 7068 | 4811 | 68.1 % | 19.7 % | +3.1 |
| Expand Borders | 7650 | 5989 | 78.3 % | 19.5 % | +2.9 |
| Develop Weaponry | 7278 | 4871 | 66.9 % | 19.3 % | +2.6 |
| Sway the Council | 7494 | 5282 | 70.5 % | 19.2 % | +2.5 |
| Amass Wealth | 7344 | 4944 | 67.3 % | 19.2 % | +2.5 |
| Populate the Outer Rim | 7626 | 6125 | 80.3 % | 18.9 % | +2.3 |
| Lead From the Front | 7644 | 4942 | 64.7 % | 18.9 % | +2.3 |
| Diversify Research | 7578 | 5576 | 73.6 % | 18.8 % | +2.1 |
| Make History | 7578 | 6263 | 82.6 % | 18.7 % | +2.0 |
| Raise a Fleet | 7644 | 5869 | 76.8 % | 18.5 % | +1.8 |
| Erect a Monument | 7446 | 5445 | 73.1 % | 18.4 % | +1.8 |
| Negotiate Trade Routes | 8124 | 6014 | 74.0 % | 18.3 % | +1.6 |
| Engineer a Marvel | 7614 | 6680 | 87.7 % | 17.6 % | +1.0 |

### Secret objectives

Available is every player (29 580); a secret only appears in the export once scored.

| Official card | Owners | Own % | Win % | Δ |
|---|---|---|---|---|
| Brave the Void | 1785 | 6.0 % | 32.7 % | +16.1 |
| Unveil Flagship | 1787 | 6.0 % | 30.1 % | +13.4 |
| Demonstrate Your Power | 2014 | 6.8 % | 29.8 % | +13.1 |
| Spark a Rebellion | 1958 | 6.6 % | 26.3 % | +9.6 |
| Dictate Policy | 994 | 3.4 % | 25.5 % | +8.8 |
| Mechanize the Military | 1516 | 5.1 % | 23.8 % | +7.1 |
| Establish Hegemony | 2053 | 6.9 % | 22.8 % | +6.1 |
| Adapt New Strategies | 1463 | 4.9 % | 22.8 % | +6.1 |
| Master the Laws of Physics | 1732 | 5.9 % | 22.5 % | +5.9 |
| Foster Cohesion | 1990 | 6.7 % | 22.0 % | +5.3 |
| Fuel the War Machine | 1750 | 5.9 % | 22.0 % | +5.3 |
| Seize an Icon | 2220 | 7.5 % | 21.9 % | +5.2 |
| Strengthen Bonds | 2227 | 7.5 % | 21.6 % | +5.0 |
| Hoard Raw Materials | 2244 | 7.6 % | 21.2 % | +4.5 |
| Threaten Enemies | 2042 | 6.9 % | 20.8 % | +4.1 |
| Gather a Mighty Fleet | 1313 | 4.4 % | 20.5 % | +3.8 |
| Become the Gatekeeper | 1410 | 4.8 % | 20.1 % | +3.5 |
| Learn the Secrets of the Cosmos | 2695 | 9.1 % | 18.9 % | +2.3 |

### Relics

| Official card | Available | Owners | Own % | Win % | Δ |
|---|---|---|---|---|---|
| Lightrail Ordnance | 29 580 | 1757 | 5.9 % | 23.4 % | +6.8 |
| Heart of Ixth | 29 580 | 1748 | 5.9 % | 20.3 % | +3.6 |

## Absol (A)

Only the relics replaced by an Absol relic are measurable; the Absol agendas (60) have no history in the export.
The three PAX copies of Shard of the Throne share one official card, so they are counted once.

| Official card | Available | Owners | Own % | Win % | Δ |
|---|---|---|---|---|---|
| Shard of the Throne | 29 580 | 1873 | 6.3 % | 50.9 % | +34.2 |
| Nano-Forge | 29 580 | 150 | 0.5 % | 26.7 % | +10.0 |
| The Obsidian | 29 580 | 1835 | 6.2 % | 25.8 % | +9.1 |
| Maw of Worlds | 29 580 | 330 | 1.1 % | 23.3 % | +6.7 |
| JR-XS455-O | 29 580 | 1843 | 6.2 % | 22.5 % | +5.8 |
| The Crown of Thalnos | 29 580 | 1730 | 5.8 % | 21.8 % | +5.1 |
| The Quantumcore | 29 580 | 1792 | 6.1 % | 21.7 % | +5.0 |
| Scepter of Emelpar | 29 580 | 1764 | 6.0 % | 21.6 % | +4.9 |
| The Prophet's Tears | 29 580 | 1786 | 6.0 % | 19.5 % | +2.8 |
| The Crown of Emphidia | 29 580 | 1256 | 4.2 % | 18.9 % | +2.2 |
| Stellar Converter | 29 580 | 948 | 3.2 % | 16.5 % | −0.2 |
| Dynamis Core | 29 580 | 492 | 1.7 % | 15.7 % | −1.0 |
| Dominus Orb | 29 580 | 882 | 3.0 % | 15.0 % | −1.7 |
| The Codex | 29 580 | 330 | 1.1 % | 10.6 % | −6.1 |

## What the data cannot see

The export stores only final per-player state, so these replaced cards get no row:

- **Action cards** (12 B), **agendas** (60 A), **promissory notes** (26), **explores** (8 B),
  **breakthroughs** (3 B), **Plot/note cards** (5 B): no per-card history, no votes, no trades.
- **Leaders** (22 B): the export records only the leader slot state (locked / unlocked / purged), not names.
- **Units** (19 B): no per-player unit inventory, only unit-related totals.
- **Absol-only relics** (Luxarch Treatise, Plenary Orbital, The Syncretone, Tyrant's Lament): they replace no
  official card, so there is no baseline.

Card names are as in the assets and the export; ΩΩ marks the Omega versions.
