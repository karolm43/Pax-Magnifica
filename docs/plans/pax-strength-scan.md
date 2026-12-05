# PAX strength scan (handoff step 0, 2026-12-05)

Text-only scan of PAX cards (assets vs the official card they replace), merged with the AsyncTI4 baseline from
[[pax-baseline-stats]] (pure TE, 6p, 29 580 player-games; baseline win rate 16.7 %). "Own %" / "Win Δ" describe
the **official** card, not the PAX one — there is no PAX game data. Correlation, not causation.
Decisions are recorded in the last section once the user makes them.

## Black Spectrum (B)

| Card | Type | What PAX changes (assets) | Official own % / win Δ | Concern | Sev |
|---|---|---|---|---|---|
| Sarween Tools `bsp_st` | tech | +exhaust: −1 per space dock on a planet in home systems | 31.9 % / −1.8 | production engine with the "home system" flag | high |
| Space Dock II `bsp_sd2` | unit | production +5 (was +4), 4 fighters, dock+planet count as home | 5.1 % / +1.1 | feeds Sarween/IE | high |
| Floating Factory II `bsp_ffac2` | unit | PRODUCTION 8 (was 7) + home flag | 31.9 %* / −1.8 | same engine | high |
| X-89 `bsp_x89c4` | tech | one kill wipes the planet's ground forces; defender keeps half | 33.0 % / +3.2 | combat swing | high |
| Instinct Training `bsp_it` | tech | AC cancel without the strategy token | 48.6 %* / −2.2 | token cost removed | high |
| Assault Cannon `bsp_asc` | tech | chosen unit type rolls twice this round | 20.3 % / +1.0 | biggest combat swing | high |
| Integrated Economy `bsp_ie` | tech | production as ACTION, forward placement | 8.2 % / +1.5 | engine | high |
| Predictive Intelligence `bsp_pi` | tech | +1 vote per structure, uncapped, readies on win | 6.1 % / +4.3 | votes | high |
| Impulse Core `bsp_ic` | tech | up to 3 ships → 3 hits + infantry | 15.0 %* / +5.0 | ×3 output | med |
| Yin Spinner `bsp_yso` | tech | commodities as research money | 85.7 %* / +0.8 | cheap tech | med |
| Self-Assembly Routines `bsp_sar` | tech | capture any own destroyed unit, re-produce | 8.5 % / −2.4 | combo-prone | med |
| Infantry II `bsp_inf2` | unit | return to a war sun anywhere; captured planet readied | 5.0 % / +3.2 | | med |
| Graviton Laser System `bsp_gls` | tech | +1 to rolls; PLANETARY SHIELD gains SUSTAIN | 6.8 % / −0.6 | defender edge | med |
| Psychoarchaeology `bsp_pa` | tech | exhaust planet w/ specialty → ready 1 tech | 10.9 % / −0.3 | re-use loop | med |
| Support for the Throne | PN | up to 2 VP | — | VP faucet | med |
| Bribery | AC | +2 votes after the tally | — | votes | med |
| Hack Election | AC | swap two players' vote counts | — | votes | med |
| Production Biomes `bsp_pm` | tech | 3 TG without the token | 17.7 %* / −4.1 | token cost removed | low/med |

`*` faction tech: n is that faction's player-games only.
Watch list: `bsp_bio`, `bsp_vpw`, `bsp_dt2`, `bsp_tactical`, `bsp_salvage`, `bsp_l4`, `bsp_direct_hit1..4`,
`bsp_ghost_squad`, `bsp_confusing_legal`, `bsp_xxchaagent`. All 27 B public objectives have harder thresholds
(longer game, not a strength problem).

## Absol (A)

| Card | Type | Concern | Official own % / win Δ | Sev |
|---|---|---|---|---|
| The Prophet's Tears | relic | passive not exhausted; ACTION: research 2 techs | 6.0 % / +2.8 | high |
| Plenary Orbital | relic | PRODUCTION 10, 8 fighters, 2 ships outside fleet pool | — (Absol-only) | high |
| Mutiny | agenda | extra VP for the speaker if all vote For | — | med |
| Committee Formation | agenda | owner counts as most votes — combos with Bribery/Hack Election | — | med |
| Maw of Worlds | relic | 1 exhaust → tech of equal prerequisites | 1.1 % / +6.7 | med |
| Shard of the Throne ×3 | relic | +2 votes each; up to 3 VP | 6.3 % / +34.2 (VP itself) | med |
| Incentive Program | agenda | most "For" votes scores a revealed objective | — | med |

No infinite loops found. `pax-karty.md` matches assets.

## Decisions

User, 2026-12-05, after two live PAX games:

- **Black Spectrum's intent is accepted:** it buffs weak cards because in the base game everyone researches the
  same (blue) technologies and some factions (e.g. Obsidian) are very weak. A buff to a weak card is not a problem
  by itself. The AsyncTI4 baseline agrees: almost every replaced tech is under 16.7 % win rate officially.
- **Production combos (space dock "home" flag + Sarween + Integrated Economy) stay:** the mod authors meant them,
  because nobody researched yellow technologies.
- **Shard of the Throne ×3 stays:** in play it is a hot potato — holding it draws attacks, so players fear it.
- **Agendas stay:** strong, and that is good.
- **X-89 Bacterial Weapon, Predictive Intelligence, Impulse Core:** keep as written, mark **watch** for the bot
  arena at the balance stage (X-89 for the version history below; PI and Impulse Core because their official
  versions already sit above the baseline, +4.3 and +5.0 pp, and BSP buffs them further).
- **Official relics kept in PAX (user 2026-12-05):** Book of Latvinia, Circlet of the Void, both Metali Void
  relics, Neuraloop, The Triad stay official — AsyncTI4 holders win 14.7-24.6 %, mid-pack (Obsidian +9.1,
  Lightrail +6.8 are higher). **The Silver Flame: keep, watch** — likely a dead draw until someone sits at 9 VP
  (its only earlier use is as a trade chip); revisit at the balance stage (option: drop it from the PAX relic deck).
- **Every other card in this file: keep.** Step 0 is closed; card tickets proceed in normal stage order.

### X-89 versions (assets)

| Version | Text (short) |
|---|---|
| base `x89_base` | ACTION: exhaust; destroy all infantry on 1 planet in a system with your BOMBARDMENT ship |
| codex1 Ω `x89` | after your BOMBARDMENT destroys ≥1 infantry, you may destroy all of the opponent's infantry there (no exhaust) |
| codex4 ΩΩ `x89c4` (current official) | double hits of your BOMBARDMENT and ground combat rolls; exhaust each bombarded planet |
| Black Spectrum `bsp_x89c4` | after you destroy ≥1 ground force in a tactical action, exhaust: destroy all of that player's remaining ground forces there; or exhaust when your ground forces would be destroyed: half (rounded up) survive |

"Destroy them all" is the design of two earlier official versions. Against codex1 Ω, BSP is limited (exhaust =
once per round, attack and defence share it) but wider (any kill triggers it, mechs included) and adds the
defensive clause.
