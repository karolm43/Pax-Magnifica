# Trailer script (version 3)

Binding rules: `docs/trailer/RULES.md`. Ticket: T-0265. Music arc approved by the user on 2026-12-09.
Version 2 (the ~2:25 cut) and version 1 (~4:46) are in git history (`git show 99fd78e4:docs/trailer/SCENARIUSZ.md`
is v1).

- Length 4:13. The trailer is internal to the group (user decision 2026-12-08), so the soundtrack licences
  are not a blocker; only Scott Buckley's music is CC-BY.
- Every game shot is recorded live (`npm run trailer:capture`, `KIND=cinema`) at 2560x1440 and 60 fps with
  2 s of handle. Title cards (T1-T12) are separate clips with alpha. Music and SFX are separate tracks. The
  edit is done in DaVinci Resolve from the FCPXML timeline.
- Times are trailer timecode. Cuts land on the measured beat grid of each track
  (`trailer-out/music/music_map.json`, made by `frontend/trailer/music_map.py`); the timeline script snaps
  every cut to the nearest beat.
- The website address on the last card is a placeholder; the user adds it in Resolve.

## Music

Render: `frontend/trailer/music-arc.ps1 -Out trailer-out/music/arc-v3-preview.wav`. Each segment is
gain-matched to -16 LUFS; the breath (C) sits at -23 LUFS.

| Trailer | Track | Track time | Role |
|---|---|---|---|
| 0:00-0:48 | Bear McCreary, *Admiral & Commander Suite* | 0:00-0:49.5, fade 1.5 s | Quiet open; hit at 0:15.4 (title) |
| 0:46.5-2:20 | Hans Zimmer, *No Time for Caution* | 0:26.3-1:59.8 | Showcase; hits land at trailer 0:48, 1:04, 1:14, 1:38, 1:53, 2:20 (hard cut) |
| 2:20-2:40 | *Stellaris Utopia* Main Title | 1:44-2:04.5 | Breath for the betrayal |
| 2:40-3:36.5 | *Stellaris Apocalypse*, For as Long as I Shall Live | 0:00-0:56.5 | Climax; entrance hit at trailer 2:47.9 |
| 3:36.5-4:13 | same | 1:12.9-1:50, fade from 4:07.6 | 16.5 s cut out between two hits (two phrases); drop at 3:55.5, final hit at 4:00.6 |

Short-term loudness of the mix: intro -18 rising to -13, showcase -14 to -17, breath -22, climax -13 to
-16, outro -25.

## Shots

Status: **rec** = recorded (T-0264), **new** = needs a fixture and a take, **card** = title card.

| # | Trailer | Shot | Status |
|---|---|---|---|
| **ACT 1 - THE THRONE** | | | |
| L1 | 0:00-0:02.5 | Studio logo on black, then *a project by* / STUDIO ADEPTUS RETARDES | rec (card) |
| L2 | 0:02.5-0:05 | SKN emblem on black, then *co-financed by* / SKN JUGOSŁAWIA | rec (card) |
| 04 | 0:05-0:15.4 | The whole galaxy at rest, centred in space | rec |
| T1 | 0:15.4-0:20 | **On the hit:** the app's start screen, warp flash, the Custodian Engine logo | new |
| 04 | 0:20-0:28 | Push from the whole galaxy onto Mecatol Rex | rec |
| T2 | 0:28-0:30 | Card: THE THRONE STANDS EMPTY | card |
| **ACT 2 - THE CONTENDERS** (cuts every 4 beats, ~2.6 s) | | | |
| 05 | 0:30-0:34 | Muaat: the figure emerges from the blur | rec |
| 07 | 0:34-0:36.5 | Mahact | rec |
| 08 | 0:36.5-0:39 | Creuss | rec |
| 09 | 0:39-0:41.7 | Letnev | rec |
| 10 | 0:41.7-0:44.3 | L1Z1X | rec |
| 06 | 0:44.3-0:48 | The Firmament, calm; in its last 4 frames one subliminal flash of the Obsidian | rec |
| **ACT 3 - THE GAME** (Interstellar, cuts on the 1 s pulse) | | | |
| T3 | 0:48-0:50 | **On the hit:** BUILD AN EMPIRE | card |
| 12 | 0:50-0:56 | Strategy card pick: cards slide onto the table | new |
| 34 | 0:56-1:04 | Tech tree (`TechnologyOverlay`): a technology is researched, its colour path lights up | new |
| 35 | 1:04-1:10 | **On the hit:** production, new ships land on the board | new |
| 14 | 1:10-1:14 | The Muaat armada flies across the galaxy, the camera follows | new (scene exists in 16) |
| 36 | 1:14-1:20 | **On the hit:** a planet is explored, a relic materialises | new |
| T4 | 1:20-1:22 | THEN THE DICE FALL | card |
| 16 | 1:22-1:28 | Space combat: fleets, d10s across the planet | rec |
| 17 | 1:28-1:32 | The d10s up close as they land | rec (from 16) |
| 18 | 1:32-1:38 | Invasion: landing, ground combat, the planet changes hands | new |
| **ACT 4 - AI BOTS** (at least 15 s) | | | |
| T5 | 1:38-1:40 | **On the hit:** CHALLENGE AUTONOMOUS AI BOTS | card |
| 40 | 1:40-1:45 | Setup wizard: "Solo vs bots", bot seats filling with difficulty and personality chips | new |
| 41 | 1:45-1:53 | A table of bots playing live with no human input: three fast cuts (fleets move, a technology is researched, a combat starts) | new |
| **ACT 5 - PAX 1.0** (27 s) | | | |
| T6 | 1:53-1:55 | **On the hit:** PAX 1.0 | card |
| 42 | 1:55-1:59 | Setup: the "PAX 1.0 game" switch flips on | new |
| 43 | 1:59-2:16 | PAX card montage, 2 s per card, each with its callout card beside it (list below) | new |
| T7 | 2:16-2:20 | 265 CARDS. REBALANCED. UNLEASHED. Hard cut on the hit | card |
| **ACT 6 - BETRAYAL** (the breath) | | | |
| 27 | 2:20-2:28 | Galactic Council: the agenda, the senate, the votes ticking up | rec |
| 25 | 2:28-2:38 | The Blade's Orchestra: the Firmament's portrait turns over into the Obsidian | rec |
| T8 | 2:38-2:40 | AND WHEN WORDS FAIL | card |
| **ACT 7 - HEROES AND WAR** (climax) | | | |
| 25 | 2:40-2:46 | The puppets take the stage: the board after the reveal | rec |
| T9 | 2:46-2:47.9 | HEROES RISE | card |
| 20 | 2:47.9-2:58 | **On the hit:** Nova Seed: Ba'al's portrait, then the supernova with the push-in | rec |
| 21 | 2:58-3:05 | Benediction | rec |
| 22 | 3:05-3:12 | Singularity Reactor | rec |
| 23 | 3:12-3:18 | Void Transference | rec |
| 24 | 3:18-3:24 | Dark Space Navigation | rec |
| 16 | 3:24-3:40 | The big battle: round stamps, volleys, wrecks, the victor | rec |
| 26 | 3:40-3:47 | Stellar Converter | rec |
| 29 | 3:47-3:55.5 | Victory screen; ends on the last beat before the drop | rec |
| **OUTRO** | | | |
| T10 | 3:55.5-4:00.6 | ONLY ONE WILL TAKE THE THRONE | card |
| T11 | 4:00.6-4:05 | **On the hit:** PAX MAGNIFICA · BELLUM GLORIOSUM with the Custodian Engine logo | card |
| T12 | 4:05-4:13 | BETA · DECEMBER 25, website placeholder; fades with the music | card |

No black hold is longer than 1 s: every black frame carries a card. The outro cards after the final hit
(T11, T12) run 12.4 s together with the music's fade.

## PAX 1.0 montage (shot 43)

Sources: `assets/config/pax.json` (counts) and `assets/data/units/` (unit numbers), read 2026-12-09.
Each callout sits beside the card in empty space, never over it.

| Order | Card on screen | Callout | Source |
|---|---|---|---|
| 1 | Space Dock II (PAX) | SPACE DOCK II · PRODUCTION +4 → +5 | `bsp_spacedock2`: `productionValue` +4 → +5, fighter capacity 3 → 4 |
| 2 | Infantry II (PAX) | INFANTRY II · FALLEN TROOPS RETURN TO THE WAR SUN | `bsp_infantry2`: captured on 6-10, placed in the home system or with a war sun |
| 3 | Prototype War Sun II (Muaat, PAX) | PROTOTYPE WAR SUN II · MAKE YOUR OWN SUPERNOVA | `bsp_muaat_warsun2`: a system with your flagship counts as a supernova for that action |
| 4 | Tyrant's Lament (relic unit) | TYRANT'S LAMENT · 3 DICE ON 5 | `tyrantslament`: combat, AFB and SPACE CANNON each 3 dice hitting on 5, SUSTAIN DAMAGE |
| 5 | Agenda deck fan | 60 ABSOL AGENDAS | `decks.agenda`: 60 cards |
| 6 | Relic deck count | 30 RELICS | `decks.relic`: 28 cards with 1 Shard of the Throne, plus 2 copies at the default `shard_copies` 3 = 30 (the Components library shows 30) |
| 7 | Technology cards fan | 47 TECHNOLOGIES REWORKED | `cards.technologies`: 47 entries |

The 265 in T7 is the sum of `cards` in `pax.json`: 60 agendas, 47 technologies, 27 public objectives,
26 relics, 22 leaders, 21 units, 18 secret objectives, 16 promissory notes, 12 action cards,
8 explorations, 5 generic cards, 3 breakthroughs.

## Title cards

English, 2 to 7 words a line, Handel Gothic for the line and Ambroise Firmin for any second line, gold
metallic gradient, animated tracking and opacity, on a dark backdrop with a slow light sweep. Each card
starts on the beat listed above.

| Card | Line |
|---|---|
| L1 | *a project by* / STUDIO ADEPTUS RETARDES, under the studio logo (`frontend/trailer/openingCards.mjs`) |
| L2 | *co-financed by* / SKN JUGOSŁAWIA, under the SKN emblem |
| T1 | CUSTODIAN ENGINE (logo) |
| T2 | THE THRONE STANDS EMPTY |
| T3 | BUILD AN EMPIRE |
| T4 | THEN THE DICE FALL |
| T5 | CHALLENGE AUTONOMOUS AI BOTS / *solo, or with your friends* |
| T6 | PAX 1.0 |
| T7 | 265 CARDS. REBALANCED. UNLEASHED. |
| T8 | AND WHEN WORDS FAIL |
| T9 | HEROES RISE |
| T10 | ONLY ONE WILL TAKE THE THRONE |
| T11 | PAX MAGNIFICA · BELLUM GLORIOSUM |
| T12 | BETA · DECEMBER 25 / *website (added in Resolve)* |

## Sound effects

Mixed on their own tracks from `assets/extra/sfx/battle/` and `assets/extra/sfx/ui/`:

| Trailer | Shot | Effect |
|---|---|---|
| 1:04 | 35 production | `warSunEnter-1.ogg` as the ships land |
| 1:10 | 14 armada | engine pass: `plasma-1.ogg` low in the mix |
| 1:22-1:32 | 16/17 | `laser-*.ogg` volleys, `explosion-*.ogg` on hits |
| 2:48-2:58 | 20 Nova Seed | `sunfire-1.ogg` on the supernova, `explosionHeavy-1.ogg` on the flash |
| 3:24-3:40 | 16 | `plasma-*.ogg`, `sustain-*.ogg`, `explosionHeavy-*.ogg` |
| 3:40 | 26 | `sunfire-2.ogg` on the beam, `explosionHeavy-2.ogg` on the planet |

## Shots still to record

12 strategy cards, 34 tech tree, 35 production, 14 armada flight, 36 exploration and relic, 18 invasion,
40 bot setup, 41 bots playing, 42 PAX switch, 43 PAX montage, and T1 (the app's start screen). Each one
needs a fixture in `frontend/trailer/fixtures/` and a scene in `frontend/trailer/cinema.trailer.ts`.
