---
id: T-0870
title: Three ready sound sets for interface and battle, switched live from /dev/sounds
status: done
owner: builder
scope: mixed
created: 2026-12-22
---

## Goal

On `/dev/sounds` the user picks "Current", "C1", "C2" or "C3" and plays a real turn and a real battle with that whole set.
They assign nothing by hand; they only say which set, and which single sounds, they like.

## Context

- User decisions 2026-12-22: direction **C, mixed**: real objects (cards, coins, metal tokens, latches) for everyday
  events and a restrained space accent for important moments (your turn, technology, activation). Battle sounds are to be
  rethought too. Voices and music are not mentioned: leave them.
- Rejected before: the synth UI set (too sharp, sounds like a synthesizer) and Kenney UI Audio. Battle samples come mostly
  from Kenney and OpenGameArt (`assets/extra/sfx/battle/SOURCES.md`), so most need a better candidate.
- The three sets are takes on C: **C1** closest to the table (dry, close objects), **C2** balanced, **C3** closest to the
  ship (latches, servos, low tones). Battle in each: weight and distance instead of arcade lasers, layered from low impact,
  body and debris; no two shots in a row sound the same.
- Restraint: hover silent or nearly so, plain clicks very quiet, a clear sound only when something happens.
- **Sources, free first.** Sonniss GDC 2026 bundle, https://gdc.sonniss.com, five zips, 7.47 GB, 347 files, with a track list
  on the page. Checked by name on 2026-12-22: about fifteen interface sounds, plus useful objects ("Casino Cards", "Board
  Game" kit, "Foley Coin Flip", "HD Lock And Mechanism", "Tower Deploy ... Servo"). Older bundles:
  https://sonniss.com/gameaudiogdc (over 200 GB: read track lists, fetch only the parts needed). CC0 files stay allowed.
- **Licence** (https://sonniss.com/gdc-bundle-license/): free use in a game, no attribution, but the sounds may not be passed
  on as sound effects, also modified. **This repository is public: no Sonniss file, raw or processed, may be committed.**
  `assets/extra/` is tracked; only `assets/extra/sfx/ui_candidates/` is ignored (`.gitignore:76-77`).
- Pipeline: `scripts/ui_sounds.py` (fetch, prepare, import; refuses packs that are not CC0, `_licence_is_cc0` 358). ffmpeg
  is installed. Levels: `frontend/src/shared/audio/uiSoundLevels.json`.
- Playback: `frontend/src/shared/audio/uiSounds.ts` (roles, `playUi` 75), `uiSoundFiles.ts` (DEV audition override 44-96),
  `frontend/src/domains/battle/battleSound.ts` (`SoundName`, `playBattleSound` 481, sample then synth fallback).
  Battle sounds have no audition override today. Manifest route: `src/api/routers/battle.py:311` and the audio manifest.
- Page: `frontend/src/pages/DevSoundsPage.tsx` (`CandidatesSection` 368, `BattleSection` 565).
- The synth stays as a tool: a set may use a tuned recipe for a role or a layer, if it no longer sounds like a synthesizer.
- Agents cannot hear. Choose by library, name, length, loudness, attack and spectral brightness (ffmpeg analysis), say so in
  `## Result`, and leave the verdict to the user.

## Steps

1. `scripts/ui_sounds.py` - Sonniss as a source with its own licence record, marked "local only"; download into the ignored
   candidates folder, resumable. The CC0 check stays for everything that may be committed.
2. Build the sets C1, C2 and C3 under the ignored candidates folder: one mapping file per set covering every `UiSound` role
   and every battle `SoundName`, 3 or more variants for frequent sounds. Trim, fade, layer and level them.
3. `frontend/src/shared/audio/uiSoundFiles.ts` and `frontend/src/domains/battle/battleSound.ts` - a DEV-only active set that
   overrides both UI and battle sounds in the running game and falls back to the current sound per missing role.
4. `frontend/src/pages/DevSoundsPage.tsx` - set switch at the top; per role "Current / C1 / C2 / C3" play buttons side by
   side for interface and battle; a "keep this one" mark per role; "Copy my choice" gives the mapping for T-0854.
5. Tests: `tests/test_ui_sounds_script.py` (a local-only source can never be imported into a tracked folder),
   `frontend/src/shared/audio/audio.test.ts`, `frontend/src/pages/DevSoundsPage.test.tsx` and the battle sound tests.
6. `## Result`: table role -> source file per set, roles without a good candidate, and total download size.

## Done when

- The user switches sets on `/dev/sounds` and hears the change in the running game without a reload, in interface and battle.
- Every role has a sound in every set or is listed as a gap; gaps are not filled with a poor sound silently.
- Loudness is even within a role across the sets, so the louder one does not win by volume.
- `git status` shows no audio file from Sonniss, and a test guards it.
- A production build ignores the audition set.

## QA

```bash
uv run pytest -q tests/test_ui_sounds_script.py tests/test_battle_sounds.py tests/test_audio.py
uv run ruff check scripts/ui_sounds.py tests/test_ui_sounds_script.py
uv run mypy scripts/ui_sounds.py tests/test_ui_sounds_script.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/audio src/domains/battle src/pages
npx vitest --run src/shared/audio src/domains/battle src/pages
```

## Out of scope

- Faction voices, music, new events that trigger sounds, buying a library (the user decides after hearing these sets),
  moving the chosen files into the game (T-0854).

## Result

**I cannot hear.** Choices were made from the track list, filenames, measured duration (ffprobe),
integrated loudness + true peak (ffmpeg loudnorm print) and HF brightness (mean volume above a
5 kHz highpass vs full-band) of every short file in parts 1-2, then trimmed/layered/levelled by
`build-sets`. The verdict is the user's, on `/dev/sounds` in the running game.

### Licence and downloads

- Licence page re-read before downloading (https://sonniss.com/gdc-bundle-license/, v2.0,
  effective 2026-08-27): royalty-free use in unlimited projects, no attribution, **but the sounds
  may not be supplied/distributed as sound effects, also modified** - matches the ticket, so no block.
- Track list (347 files, linked sheet) read first; zip central directories range-read to map
  libraries to parts. Only **part 2** (1,418,237,636 B; Board Game kit, HD Lock, Tower Defense,
  UI libraries, Colossal/Ultra impacts, trailer booms/alarms, melee weapons) and **part 1**
  (1,301,592,146 B; Casino Cards, Antique metals/clocks/typewriter/telephone/luggage, historical
  weapons, bass drops) were fetched: **2,719,829,782 B total (~2.72 GB)**, free disk checked
  before each zip (153 GB free). Parts 3-5 hold no UI/weapon libraries per the track list.
- Extracted audio-only into new empty folders under the git-ignored
  `assets/extra/sfx/ui_candidates/raw/sonniss-2026-part{1,2}/` (130 + 82 audio files; zips deleted
  after extract). Built sets: 176 `.ogg` files, 2,524,567 B total, under `ui_candidates/set-c{1,2,3}/`
  with `sets.json` (the builder definition, also ignored).
- Final licence check: `git status --porcelain` shows **no** `ui_candidates`/Sonniss path at all;
  `git ls-files assets/extra/sfx/ui_candidates` is empty (nothing tracked there);
  `git check-ignore -v` confirms `.gitignore:77` covers the set packs, `raw/` and `sets.json`.
  Production `npm run build` succeeds and `dist/` contains no candidate `.ogg`.

### Changed files

- `scripts/ui_sounds.py` - Sonniss sources (parts 1-5) marked `local_only` with their licence
  record; resumable streaming download (Range resume, disk-space check before writing, generic
  UA); `_extract_audio_zip` (audio only, fresh folder, traversal refused); prepare accepts
  CC0 **or** LOCAL ONLY; `import` refuses local-only packs and any built set pack
  (`_pack_is_local_only`, incl. the set pack's own SOURCE.txt); `build-sets` renders
  `sets.json` (trim/gain/delay layers, amix, loudnorm to role LUFS / battle -20 LUFS, measured
  second pass when one-pass loudnorm misses by >1 LU; sequential ffmpeg = 1 process).
- `src/api/routers/battle.py` - `/battle/sounds` additionally returns `candidates`
  (`{pack: [files]}` from `ui_candidates/`, `raw/` excluded); shipped samples unchanged.
- `frontend/src/shared/audio/soundSets.ts` (new) - DEV-only store: active set + per-role keeps
  in localStorage, production getters return "current" and never read/write.
- `frontend/src/shared/audio/uiSounds.ts` - set resolution before the audition assignment,
  set files play at unity (already role-levelled), missing/failed file falls back down the
  existing chain; variants no longer repeat the identical file twice in a row (per role+source).
- `frontend/src/domains/battle/battleSound.ts` - candidate packs from the index, lazy decoded
  candidate playback through the same bus/gain/mute path, `playBattleSetSound` + `forceCurrent`
  for the dev page; missing/unloadable set file falls back to shipped/synth.
- `frontend/src/pages/DevSoundsPage.tsx` (+module CSS) - "Sound sets" section at the top:
  Current/C1/C2/C3 switch (hidden entirely when no set pack exists), per-role
  Current/C1/C2/C3 play buttons for UI and battle, per-role "Keep" chips, "Copy my choice"
  JSON (resolved ui+battle mapping for T-0854). Faction voices and music sections untouched.
- Tests: `tests/test_ui_sounds_script.py`, `tests/test_battle_sounds.py`,
  `frontend/src/shared/audio/{audio.test.ts,soundSets.test.ts}`,
  `frontend/src/domains/battle/battleSound.test.ts` (new),
  `frontend/src/pages/DevSoundsPage.test.tsx`.

### Role -> source per set

Short stems (vendor suffixes dropped, truncated); full paths in `ui_candidates/sets.json`.
`+` = layered, `trimN` = duration_ms, `@N` = start_ms. Omitted roles (battle.rifle,
battle.infantryDeath) are GAP in all three sets - see Gaps.

| role | C1 | C2 | C3 |
|---|---|---|---|
| ui.hover | CLOCKTick_Crooked Antique ClockAntique(trim600) | Interface Pop High Short<br>Interface Percussion Snap(trim400) | MECHMisc_Tool Tape Measure Pull Retrac(trim900) |
| ui.click | UIClick_UI Button Analog Vintage Doubl<br>COMType_Typewriter Space Key, Typewrit<br>METLImpt_Metal Old File Impact Tap Aga | Interface Percussion Snap<br>Interface Accept Glassy Snap<br>Interface Plucks Happy | ROBTMvmt_Tower Deploy Hitech Robot Mot(trim800)<br>MACHMech_Mechanism Counting Machine In |
| ui.select | GAMECas_Pick Up Multiple Cards At Once<br>GAMEBoard_Game Play Piece Action Organ<br>Encyclopedia Glossy Page Turn Muted | Button Arp Twinkle(trim900)<br>Interface Accept Glassy Snap | Readout Thin Long(trim1100)<br>Cartoon Pull Swoosh Readout(trim1100) |
| ui.open | OBJLug_Suitcase Opening and Closing, A(trim1500)<br>CLOTHFlp_Action Inventory Open Flip Cl | A4 Printing Paper Rattle Page Turn Tai(trim1100) | Roomtone Space Ship Interior Muted(trim1800)<br>Psycho Glitched Screechy Tones Noise(trim1800) |
| ui.close | OBJLug_Suitcase Being Locked, Antique (trim1200)<br>VEHInt_CUP HOLDER, RELEASE 1Car Foley  | Deny Muted<br>Interface Deny Low Fat Dark | DSGNBass_Bass Drop & Downer Fast 16Bas(trim1400) |
| ui.confirm | Ting Coins(trim900)<br>Foley Coin Flip Single Fast | Game Entry Happy Short<br>Interface Accept Glassy Snap | UIAlert_Collect Scifi Futuristic Elect<br>Interface Arp Reveal Down Long(trim800) |
| ui.activate | MECHLtch_Click Deep Mechanism Latch Bu<br>MACHMech_Mechanism Counting Machine In | Interface Sci-Fi Ping Down<br>Interface Arp Reveal Down Long(trim800) | DSGNStngr_Action Deploy Units Sword Sl(trim1400)<br>ROBTMvmt_Tower Deploy Hitech Robot Mot(trim800) |
| ui.draw | GAMECas_Dealing 3Casino Cards Vol 1(trim1800)<br>PAPRHndl_Game Play Cards Dry Show Flip<br>GAMECas_Automatic Shuffler, Shuffling (trim1200) | Cofetti Whoosh Pluck Spill(trim1300) | Woosh Debris(trim1400) |
| ui.tech | METLMvmt_  Tinkering Antique LockAntiq(trim1200) | Interface Arp Reveal Down Long<br>MAGAngl_Magic Light Spell Enchantment (trim1500) | magic, energy flow, astonishment-001(trim2200) |
| ui.relic | GAMEMisc_Magic Creation 23APPlicable S(trim1500) | UIMisc_Kalimba 3 UpAPPlicable Sounds<br>TOONMisc_Bird Flutes 3APPlicable Sound | magic, drone, tension, spellbound, eva(trim2200) |
| ui.error | COMType_Typewriter Carriage Movement, (trim1200) | Cartoon Confused Dizzy(trim1100) | Cartoon Transition Bass Down(trim1400) |
| ui.drop | GAMEBoard_Event Board Reset Organic Mu<br>GAMEBoard_Game Play Piece Action Organ | Cartoon Pops Random Sequence Reverb(trim1000) | DSGNBass_Bass Drop & Downer Medium 04B(trim1700) |
| ui.transition | Newspaper Static Foley Rummage(trim1500) | Woosh Sweep Slide Infographics Basic<br>Vibrato Impact Snap Spin Transition(trim1200) | Transition Braam Slow Dark Creepy(trim2200) |
| ui.turn | COMTelph_Antique Telephone Ear Piece F<br>METLMvmt_  Opening Lid Of Antique Blow | DSGNStngr_Power Up Bright Positive Suc(trim1200) | EffectiveTrailer_Alarms_Vol2_HalfNotes(trim1600) |
| ui.notify | METLMvmt_  Antique Measuring TapeAntiq | UIAlert_Collect Scifi Futuristic Elect | EffectiveTrailer_Alarms_Vol2_QuarterNo(trim1300) |
| ui.tick | CLOCKTick_Crooked Antique ClockAntique(trim500)<br>EQUISprt_Climbing Gear, Flicking Carab(trim900) | Interface Percussion Snap(trim300)<br>Interface Pop High Short(trim300) | MECHMisc_Tool Tape Measure Pull Retrac(trim700)<br>CLOCKTick_Crooked Antique ClockAntique(trim400) |
| b.fleetEnter | AEROJet_Blast Off CleanAir Designed(trim2800) | AEROJet_Unidentified EncounterAir Desi(trim3000) | Roomtone Space Ship Interior Muted(trim2500) |
| b.warp | GLASMvmt_Whoosh Glass Crystal Fragment(trim1700) | WINDDsgn_Wind, Rush, Whoosh, Long x5 0(trim1200) | Psycho Glitched Screechy Tones Noise(trim2000) |
| b.arrive | Impact Cut Sweep(trim1600)+WEAPBlnt_Spear And Stick Impact, Woode(+80ms,-4dB,trim1400) | Impact Cut Sweep(trim1500)+Transition Frantic Shaker Snap(+120ms,-8dB,trim1200) | ROBTMvmt_Tower Deploy Hitech Robot Mot(trim1000)+METLImpt_Metal Bangs, Metal Hits, Bang(-6dB,trim1400) |
| b.arriveHeavy | Impact Cut Sweep(trim1800)+DSGNBass_Bass Drop & Downer Medium 04B(-6dB,trim1700) | Transition Braam Slow Dark Creepy(trim2000)+Impact Hit Rapid Chord Reverb(-7dB,trim1700) | Transition Braam Slow Dark Creepy(trim2300)+DSGNBass_Bass Drop & Downer Slow 07Bas(-6dB,trim1900) |
| b.dockForge | MACHMech_Mechanism Counting Machine In | ROBTMvmt_Tower Deploy Hitech Robot Mot(trim1000) | Dark Industrial Ambience(trim1800) |
| b.laser | WEAPWhip_WHIP Snap Crack 05(trim900) | ELECMisc_Impact Electric Tonal Deep Mo(trim1700) | ice, surface cracking, fissure, fast, (trim1400) |
| b.plasma | METLImpt_METAL SWING HIT Weapon Swing (trim1600) | FIREWhsh_Whoosh Fire Deep Growl Monste(trim1700) | magic, action gesture, evil presence, (trim1800) |
| b.flak | Transition Frantic Shaker Snap(trim1300) | Cartoon Pops Random Sequence Reverb(trim1000) | ice, block of ice crushed, heavy-015(trim1500) |
| b.impact | FGHTImpt_4 x Punch, Body 02Cinematic F(trim1300)<br>WEAPBlnt_Spear And Stick Impact, Woode(trim1500) | GORESplt_Gore Designed Transient Heavy(trim1400) | WATRImpt_Impact Water Deep Submerge Bu(trim1500) |
| b.explosion | EXPLDsgn_Explosion Small Blast Enemy D(trim1400) | Impact Hit Rapid Chord Reverb(trim2000) | Woosh Debris(trim1700) |
| b.explosionHeavy | Impact Cut Sweep(trim1900)+DSGNBass_Bass Drop & Downer Fast 16Bas(-5dB,trim1500) | EffectiveTrailer_Booms_Vol2_011(trim3200)+DSGNBass_Bass Drop & Downer Slow 10Bas(-8dB,trim2000) | EffectiveTrailer_Booms_Vol2_011(trim3000)+DSGNBass_Bass Drop & Downer Slow 10Bas(-7dB,trim2200) |
| b.sustain | Interface Sci-Fi Ping Down(trim800) | magic, energy flow, astonishment-001(trim1800) | magic, drone, tension, spellbound, eva(trim1800) |
| b.warSunEnter | Transition Braam Slow Dark Creepy(trim2200) | EffectiveTrailer_Booms_Vol2_075(trim3200) | EffectiveTrailer_Booms_Vol2_075(trim3000) |
| b.sunfire | FIREWhsh_Whoosh Fire Deep Growl Monste(trim1900) | FIREWhsh_Whoosh Fire Deep Growl Monste(trim1600,@400) | FIREWhsh_Whoosh Fire Deep Growl Monste(trim1900) |
| b.missile | ELECMisc_Impact Electric Tonal Deep Movement(trim1700) | Woosh Sweep Slide Infographics Basic | WINDDsgn_Wind, Rush, Whoosh, Long x5 0(trim1400) |
| b.assaultCannon | Impact Hit Rapid Chord Reverb(trim1900)+DSGNBass_Bass Drop & Downer Slow 10Bass Drop(-6dB,trim1800) | EffectiveTrailer_Booms_Vol2_214(trim2800)+Impact Hit Rapid Chord Reverb(+120ms,-6dB,trim1700) | EffectiveTrailer_Booms_Vol2_214(trim2600)+DSGNBass_Bass Drop & Downer Fast 12Bas(-6dB,trim1800) |
| b.retreatHorn | EffectiveTrailer_Alarms_Vol2_QuarterNo(trim1300) | EffectiveTrailer_Alarms_Vol2_WholeNote(trim1700) | EffectiveTrailer_Alarms_Vol2_HalfNotes(trim1600) |
| b.retreat | AEROJet_Blast Off CleanAir Designed(trim2500,@1500) | AEROJet_Blast Off CleanAir Designed(trim2600) | AEROJet_Unidentified EncounterAir Desi(trim3000) |
| b.diceThrow | GAMEBoard_Event Board Reset Organic Mu(trim1100) | GAMECas_Automatic Shuffler, Shuffling (trim1600) | MACHMech_Mechanism Counting Machine In+METLImpt_Metal Old File Impact Tap Aga(+90ms,-6dB) |
| b.diceClack | METLImpt_Metal Old File Impact Tap Aga<br>CLOCKTick_Crooked Antique ClockAntique(trim400) | Ting Coins(trim700)<br>GAMEBoard_Game Play Piece Action Organ | CLOCKTick_Crooked Antique ClockAntique(trim400)<br>METLImpt_Metal Old File Impact Tap Aga |
| b.rifleShot | WEAPWhip_WHIP Snap Crack 05(trim700) | Transition Frantic Shaker Snap(trim900) | ice, crack, ice block snapping-001(trim1200) |
| b.mechCannon | METLImpt_METAL SWING HIT Weapon Swing (trim1500) | DSGNStngr_Action Deploy Units Sword Sl(trim1600) | DSGNStngr_Action Deploy Units Sword Sl(trim1500) |
| b.groundBlast | EXPLDsgn_Explosion Small Blast Enemy D(trim1200) | EXPLDsgn_Explosion Small Blast Enemy D(trim1200,@300) | EXPLDsgn_Explosion Small Blast Enemy D(trim1400) |
| b.bulletHit | Arrow Hit Rattle(trim900) | Arrow Hit Rattle(trim800) | GLASMvmt_Whoosh Glass Crystal Fragment(trim1200) |
| b.armorHit | METLImpt_Metal Old File Impact Tap Aga<br>WEAPArmr_Metal Shield Spin On Floor, B(trim1400) | WEAPArmr_Metal Shield Spin On Floor, B(trim1300) | METLImpt_Metal Bangs, Metal Hits, Bang(trim1200) |
| b.bodyFall | WOODImpt_Wooden Hit, Dark, Heavy Hit, (trim1500) | PAPRMisc_Pile Of Antique Books Falling(trim1200) | PAPRMisc_Pile Of Antique Books Falling(trim1200) |
| b.mechPowerDown | DSGNBass_Bass Drop & Downer Slow 07Bas(trim1900) | DSGNBass_Tone Downer (Reverb)Bass Drop(trim2000) | DSGNBass_Rattling Downer 3Bass Drops a(trim2000) |
| b.mechCollapse | WEAPBlnt_Spear And Stick Impact, Woode(trim1600)+METLImpt_Metal Bangs, Metal Hits, Bang(+150ms,-4dB,trim1500) | Impact Cut Sweep(trim1700)+METLImpt_Metal Bangs, Metal Hits, Bang(+120ms,-5dB,trim1500) | Transition Braam Slow Dark Creepy(trim2000)+METLImpt_Metal Bangs, Metal Hits, Bang(+150ms,-5dB,trim1500) |
| b.mechStep | ROBTMvmt_Tower Deploy Hitech Robot Mot(trim900) | ROBTMvmt_Tower Deploy Hitech Robot Mot(trim700,@200) | ROBTMvmt_Tower Deploy Hitech Robot Mot(trim900) |
| b.dropPod | DSGNBass_Bass Drop & Downer Medium 15B(trim1700) | DSGNBass_Bass Drop & Downer Medium 15B(trim1600) | DSGNBass_Jump Start Drop 3Bass Drops a(trim1700) |
| b.podLand | Impact Cut Sweep(trim1300)+WOODImpt_Wooden Hit, Dark, Heavy Hit, (+60ms,-3dB,trim1300) | GORESplt_Gore Designed Transient Heavy(trim1300)+WOODImpt_Wooden Hit, Dark, Heavy Hit, (+80ms,-4dB,trim1300) | EffectiveTrailer_Booms_Vol2_075(trim2400)+WOODImpt_Wooden Hit, Dark, Heavy Hit, (+80ms,-5dB,trim1300) |

### Gaps and honest limits

- **Coverage: UI 16/16 roles in every set; battle 31/33.** `rifle` (automatic burst) and
  `infantryDeath` have no file in any set - parts 1-2 (and per the track list, parts 3-5 too)
  contain no gunfire and no usable death shout; both fall back to the current sound, listed,
  not silently filled. `rifleShot` uses whip/ice/shaker cracks as nearest candidates.
- Single-variant roles (no 3+ variants possible from this pool): most C3 UI roles and many
  battle roles; frequent UI roles (click/select/draw/tick/hover) have 2-3 variants.
- The bundle gives 3-4 files per library, so some hero files repeat across sets with different
  trim/gain/layers (disclosed in the table): `sunfire` (Fire Growl, all sets), `groundBlast`
  (Anime explosion, all sets), `mechStep`/`dockForge` (Tower servo), `bulletHit` Arrow Hit
  (C1/C2), `bodyFall` book pile (C2/C3), `dropPod` Bass Medium 15 (C1/C2), `explosionHeavy`
  Trailer Boom 011 (C2/C3), diceClack metal tap/clock (C1/C3).
- Long-loop sources were trimmed from the start after leading-silence removal (antique clock
  60 s, Metal Bangs 180 s, alarms 30 s, trailer booms 15-17 s, emotion/drone loops 19-72 s).
  Where inside those loops the interesting hit sits could not be verified by ear - expect some
  trims to be duller than intended; `start_ms` picks (C1 retreat @1500, C2 sunfire @400,
  C2 groundBlast @300, C2 mechStep @200) are blind guesses.
- Loudness measured on the 176 built files (ffmpeg loudnorm, gated files excluded): median
  per-role spread across C1/C2/C3 is **1.0 LU**. Worst spreads: notify 7.8, error 7.1, tech 6.6,
  mechCollapse 6.4, bodyFall 5.8, transition 5.6 LU - sparse-peak recordings (e.g. C1 tech:
  -26.9 LUFS at -2.16 dBTP) cannot reach the role target within the -1.5 dBTP cap, so their
  integrated loudness stays low although their peaks are comparable. 18 very short files gate
  to -inf LUFS (unmeasurable integrated, loudness set by the one-pass loudnorm).
- Whether loose `.ogg` files inside a shipped game build are licence-clean is **not** decided
  here (plan says ask Sonniss before the public beta); these sets are audition-only and the
  import guard keeps them out of tracked assets regardless.

### QA (ticket commands, real output)

- `uv run pytest -q tests/test_ui_sounds_script.py tests/test_battle_sounds.py tests/test_audio.py`
  -> **57 passed**.
- `uv run ruff check scripts/ui_sounds.py tests/test_ui_sounds_script.py` (+ test_battle_sounds)
  -> **No issues found**.
- `uv run mypy scripts/ui_sounds.py tests/test_ui_sounds_script.py` -> **Success: no issues**.
- `npx tsc --noEmit -p tsconfig.app.json` -> **TypeScript: No errors found**.
- `npx eslint src/shared/audio src/domains/battle src/pages` -> **ESLint: No issues found**.
- `npx vitest --run src/shared/audio src/domains/battle src/pages` -> **69 files, 765 tests passed**.
- Extra: `npm run build` succeeds; no candidate `.ogg` anywhere in `dist/`.
- Skipped: full backend suite and `tests/engine` (ticket QA is targeted; other builders own
  core/engine/api changes in this tree). No live-server audition was done by the agent (cannot
  hear); the user audition is the acceptance step.

### Anti-vacuity

Temporarily disabled the production changes by editing only my own files (UI set resolution
forced to "current", battle `tryPlaySetSound` forced false, DevSoundsPage section forced
null, Python import guard forced `if False`), then re-ran the new tests:

- Python: `test_import_refuses_local_only_pack` and `test_import_refuses_built_set_pack` FAILED
  with `Failed: DID NOT RAISE ValueError` (tests/test_ui_sounds_script.py:521) - the guard is
  what refuses them.
- Frontend (audio.test + battleSound.test + DevSoundsPage.test): **8 failed, 63 passed** -
  `active sound set plays its file live`, `sound set never repeats the identical variant`,
  `per-role keep wins over the active set`, `a set file that fails to play falls back`,
  `plays set candidates live...`, `battle mute and the effects volume still apply`,
  `forceCurrent bypasses the active set`, and the DevSoundsPage set-switch test.
- Restored all four edits; green rerun: pytest **57 passed**, ruff/mypy clean, vitest
  targeted **81 passed**, tsc+eslint clean.

### Attempt 2

Rework after both reviews (CHANGES_REQUESTED). Same source choices - the sets were rebuilt by
rendering to a staging folder and swapping into place, so the page kept working throughout;
no new downloads.

1. **Licence gate fails closed everywhere.** `import` now runs `_require_importable_pack`
   before any raw-file lookup: only an explicit `Licence: CC0` record in
   `raw/<pack>/SOURCE.txt` counts as CC0; missing/unknown/local-only is refused. Built sets
   are never importable: the `Built-Set: true` marker written into every set's SOURCE.txt
   **before any audio** travels with a renamed/copied folder (and the `set-c*` names are
   refused outright). `build-sets` likewise refuses any origin pack without an explicit
   CC0 or LOCAL ONLY record, before writing anything. The docstring states the limit: a
   hand-edited false CC0 record is out of reach of the script - the records are the trust
   boundary. New tests: origin without a record, LOCAL ONLY origin (into a marked set),
   renamed copy of a built set (refused before the raw lookup - no raw file exists in the
   test), interrupted build (live set untouched, staging SOURCE.txt already marked).
2. **One candidate-list source.** `candidates` removed from `/battle/sounds` (route back to
   `{sounds, files}`); battle playback reads `ui_candidates` from the audio manifest, grouped
   once at load (`ensureCandidateGroups`). A click before the list has loaded waits for it
   and then plays exactly once (set file, else current sound). Tests both paths without
   preloading (delayed manifest): candidate plays once; missing role falls back to the
   shipped sample once.
3. **Loudness levelled down to a common reachable level.** After rendering, each role's
   variants are measured (integrated LUFS + true peak); the role level is
   `min(target, min over variants of LUFS + (-1.5 - TP))`, and louder variants are turned
   **down** to it. Measured after the final rebuild (`ui_candidates/set-loudness.json`),
   every finite role is now within **0.7 LU across sets** (worst: battle.groundBlast 0.7,
   battle.arrive 0.4, battle.armorHit/podLand/rifleShot/warSunEnter/dropPod/ui.open 0.3) -
   target ≤2 LU met for all 47 roles with finite measurements. Exceptions (18 gated
   integrated-LUFS files, peaks -1.0…-10.4 dBTP, loudness set by one-pass loudnorm):
   battle.diceClack (c1/c2/c3 -2), battle.dockForge c1 (-1.0), ui.activate c1 ×2
   (-1.9/-1.0), ui.click c1 (-2.7) + c3 (-1.0), ui.confirm c3 (-1.7), ui.draw c1 (-2.0),
   ui.drop c1 (-1.9), ui.hover c2 (-10.4), ui.notify c2 (-1.7), ui.select c1 ×2
   (-2.2/-1.9), ui.tick c2 ×2 (-2.2) + c3 (-5.1). Versus the **current** shipped sound
   (mean shipped LUFS per role), the sets' reachable level differs most on:
   battle.mechPowerDown -9.42 LU (reachable -23.75 vs current -14.33),
   battle.sustain -8.53 (-20.0 vs -11.47), battle.retreatHorn -8.24 (-20.0 vs -11.76),
   battle.warSunEnter -7.18 (-23.18 vs -16.0), battle.arrive -5.6, battle.bodyFall -5.42,
   battle.explosion -4.83, battle.arriveHeavy -4.77; largest positive:
   battle.rifleShot +4.38 (-20.0 vs -24.38). Full per-role table is in `set-loudness.json`
   (ignored folder) and the builder log lines `loudness <kind>.<role>: reachable …`.
   Note some set levels had to come down a lot because one sparse variant caps the role
   (e.g. warSunEnter reachable -23.18 vs battle target -20): sets match each other, but
   sit below the shipped sound there - the user hears that difference when switching.
4. `build-sets` renders to `.sets-build-tmp/` and swaps finished sets into place, so files
   dropped from the definition disappear (test: stale files pre-seeded in the live pack are
   gone after a rebuild) and an interrupted build leaves the live sets untouched.
5. Candidate files are grouped once at load (battle `ensureCandidateGroups`, UI grouped in
   `preloadUiSounds`), not per play.
6. The old Candidates section hides the `set-c*` packs and says single-file overrides do
   not apply while a sound set is active (the set/keep wins).
7. A set that is not built cannot be activated: its switch chip is disabled, the click
   handler refuses it, and a stale stored choice displays/plays as Current.
8. Downloads: resume only with a matching ETag/Last-Modified sidecar (changed or
   unrecorded partials are discarded and restarted); only sonniss.com hosts are allowed,
   including after redirects (`_SonnissRedirectHandler`); 4 GiB size cap checked before
   writing; an incomplete download or a failed extraction deletes the bad `.part` (+meta).
   Fake-server tests: 200-instead-of-206 restart, size mismatch cleanup, changed-ETag
   restart, foreign-host URL/redirect rejection, bad-zip cleanup.
9. Preview buttons use the shared `pickUiVariant` (same no-repeat sequence/keys as the
   game); battle previews already went through `playBattleSetSound`'s picker.
10. Battle roles with no file in any built set show a short `plays current` marker on
    /dev/sounds (rifle and infantryDeath in the built sets).
11. "Copy my choice" now emits an explicit decision record
    `{decision: "sound-choice", ticket: "T-0870", preparedFor: "T-0854", soundSet, keeps,
    ui/battle: {role: {set, files, origins}}}` - not an import mapping.
12. `z-index: var(--z-toast)` (literal fallback dropped; token exists in
    `zIndexVariables.css`). DEV storage helpers shared via new `devStorage.ts`
    (`isDevBuild/readDevStorage/writeDevStorage`), used by both `uiSoundFiles.ts` and
    `soundSets.ts`.

### Attempt 2 QA (real output)

- `uv run pytest -q tests/test_ui_sounds_script.py tests/test_battle_sounds.py
  tests/test_audio.py tests/test_tickets.py` -> **82 passed**.
- `uv run ruff check scripts/ui_sounds.py tests/test_ui_sounds_script.py` ->
  **No issues found**; `uv run mypy scripts/ui_sounds.py tests/test_ui_sounds_script.py`
  -> **Success: no issues found**.
- `npx tsc --noEmit -p tsconfig.app.json` -> clean; `npx eslint src/shared/audio
  src/domains/battle src/pages` -> clean.
- `npx vitest --run src/shared/audio src/domains/battle src/pages` -> **69 files,
  767 tests passed**. (One earlier full run flaked under parallel load - DevSoundsPage +
  DevFxPage timing - while both files passed individually; the final full run is green.)
- Licence check: `git status --porcelain` shows no `ui_candidates`/Sonniss path;
  `git ls-files assets/extra/sfx/ui_candidates` is empty; `git check-ignore -v` confirms
  `.gitignore:77` for set packs, `raw/` and `set-loudness.json`.
- Sets rebuilt three times with the new builder (staging swap; identical measured numbers
  on the final rebuild - deterministic). Skipped: full backend suite / `tests/engine`
  (ticket QA is targeted; other builders own those areas).
- Blocking `/static/extra/sfx/ui_candidates` in network mode: **not yours** per the review
  dispatch - recorded separately by the orchestrator, untouched here.

### Attempt 2 anti-vacuity

Temporarily disabled by editing only my own files (import-guard call removed and
`_validate_sonniss_url` forced to return; battle candidate-wait branch forced off;
SoundSetsSection forced to `return null`), then ran the new tests:

- Python: **9 failed, 5 passed** - the four foreign-host URL cases
  (`test_validate_sonniss_url_rejects_foreign_hosts[https://evil.example/x.zip]` etc.),
  `test_redirect_handler_rejects_foreign_host`, `test_import_refuses_local_only_pack`,
  `test_import_refuses_built_set_pack`, `test_import_refuses_renamed_copy_of_built_set`,
  `test_import_refuses_pack_without_cc0_record` (the unguarded import wrote
  `ui/click.ogg` and `LICENSES.md` in the test tree).
- Frontend: **3 failed, 27 passed** - both new no-preload battle tests
  (`without preloading, a click waits for the candidate list…`,
  `…a role missing from the set falls back…`) and the DevSoundsPage set-switch test.
- Restored all edits; green rerun: pytest **82 passed** (incl. test_tickets), targeted
  vitest **83 passed**, full ticket vitest **767 passed**, tsc/eslint/ruff/mypy clean.

### Attempt 3

1. **Loudness redone.** One measurement for every file: files shorter than 3 s are looped to
   ≥3.2 s before the loudnorm reading, so nothing gates to -inf (new test with a generated
   120 ms click and a sparse burst train, both finite). Role target = the **current shipped
   sound's** measured level (same method, measured once in the builder) where a current file
   exists, else `uiSoundLevels.json` (battle defaults to -20 LUFS). Variants are brought to
   the target with cumulative gain corrections plus a gentle peak limiter
   (`alimiter=limit=0.891:level=false` - the auto makeup gain default was defeating it);
   roles are never turned down to fit their sparsest variant. Two bugs found by measuring:
   correction passes re-rendered from raw each time (gains now accumulate), and the
   limiter's default auto-level undid the cap (now off, peaks judged by true peak from
   loudnorm, sample peak only as labelled fallback). Final measured table (LUFS, loop
   method; full data in `set-loudness.json`): **45 of 47 roles within 2 LU spread and
   3 LU of target.** Remaining exceptions, with numbers:
   - `battle.flak`: C1 -13.03 / C2 -10.89 / C3 -10.72 vs target -8.79 (current) -
     C1 is -4.2 LU off after ~7.4 dB limiting; spread 2.31. The shipped flak samples
     measure extremely hot under the loop method; densified layers (below) got C2/C3
     within ~2 LU.
   - `ui.tech`: C1 -22.30 vs C2 -20.19 / C3 -20.01, target -20.0 (levels) - spread 2.29,
     C1 -2.3 LU off after ~5 dB limiting (sparse tinkering peaks).
   Source swaps forced by the >8 dB limiting rule (named, same downloaded pool):
   `ui.notify` C1 Antique Measuring Tape (8.6 dB needed) -> Ting Coins (trim 700);
   `battle.mechPowerDown` C1 Bass Drop Slow 07 (8.6 dB) -> Bass Drop Fast 16 (trim 1700).
   `battle.flak` kept its sources but densified: C1/C2 now 4 staggered bursts
   (0/90/180/270 ms, -3/-3/-3/-4 dB), C3 two bursts (0/150 ms). UI importance order is the
   levels-table order (hover -34 < tick -30 < click/select -27 < close -26 < drop/confirm/
   open -24 < draw/transition/error -22 < notify/turn/tech/relic -20) — now true in the
   built files too (see table: tech/notify are no longer quieter than click).

   | role | C1 | C2 | C3 | target |
   |---|---|---|---|---|
   | battle.armorHit | -22.88 | -22.94 | -22.99 | -23.01 (current) |
   | battle.arrive | -15.57 | -15.07 | -14.78 | -14.61 (current) |
   | battle.arriveHeavy | -16.55 | -16.42 | -16.47 | -16.38 (current) |
   | battle.assaultCannon | -20.84 | -19.93 | -19.98 | -20.37 (current) |
   | battle.bodyFall | -19.61 | -20.04 | -20.04 | -19.58 (current) |
   | battle.bulletHit | -27.63 | -27.62 | -27.9 | -27.6 (current) |
   | battle.diceClack | -27.62 | -27.41 | -27.62 | -27.45 (current) |
   | battle.diceThrow | -28.54 | -28.63 | -28.62 | -28.64 (current) |
   | battle.dockForge | -17.17 | -17.8 | -17.55 | -17.4 (current) |
   | battle.dropPod | -22.25 | -22.24 | -22.07 | -22.0 (current) |
   | battle.explosion | -19.06 | -19.17 | -19.41 | -19.08 (current) |
   | battle.explosionHeavy | -18.67 | -18.37 | -18.39 | -18.3 (current) |
   | battle.flak | -13.03 | -10.89 | -10.72 | -8.79 (current) |
   | battle.fleetEnter | -16.43 | -16.53 | -16.77 | -16.34 (current) |
   | battle.groundBlast | -18.64 | -18.69 | -18.58 | -18.39 (current) |
   | battle.impact | -23.23 | -22.95 | -22.84 | -22.98 (current) |
   | battle.laser | -17.77 | -17.65 | -17.78 | -17.73 (current) |
   | battle.mechCannon | -23.75 | -23.27 | -23.46 | -23.3 (current) |
   | battle.mechCollapse | -24.69 | -24.4 | -24.49 | -24.19 (current) |
   | battle.mechPowerDown | -14.12 | -14.59 | -14.15 | -14.13 (current) |
   | battle.mechStep | -18.38 | -18.12 | -18.38 | -18.15 (current) |
   | battle.missile | -18.01 | -18.58 | -18.13 | -18.08 (current) |
   | battle.plasma | -17.57 | -17.3 | -17.16 | -17.13 (current) |
   | battle.podLand | -17.54 | -17.41 | -17.46 | -17.2 (current) |
   | battle.retreat | -22.94 | -22.98 | -22.64 | -22.48 (current) |
   | battle.retreatHorn | -12.63 | -13.39 | -12.18 | -12.16 (current) |
   | battle.rifleShot | -25.02 | -24.55 | -24.53 | -24.57 (current) |
   | battle.sunfire | -17.99 | -17.68 | -17.99 | -17.77 (current) |
   | battle.sustain | -11.26 | -11.81 | -11.39 | -10.97 (current) |
   | battle.warSunEnter | -16.95 | -16.92 | -17.17 | -16.72 (current) |
   | battle.warp | -17.11 | -17.13 | -17.19 | -17.12 (current) |
   | ui.activate | -21.81 | -20.86 | -21.02 | -21.0 (levels) |
   | ui.click | -27.24 | -27.05 | -27.06 | -27.0 (levels) |
   | ui.close | -25.88 | -26.18 | -26.02 | -26.0 (levels) |
   | ui.confirm | -24.16 | -23.97 | -24.05 | -24.0 (levels) |
   | ui.draw | -23.31 | -23.31 | -22.86 | -23.0 (levels) |
   | ui.drop | -23.88 | -23.98 | -24.05 | -24.0 (levels) |
   | ui.error | -22.15 | -21.95 | -22.02 | -22.0 (levels) |
   | ui.hover | -33.91 | -34.28 | -33.94 | -34.0 (levels) |
   | ui.notify | -20.84 | -21.09 | -21.01 | -21.0 (levels) |
   | ui.open | -24.14 | -24.33 | -24.27 | -24.0 (levels) |
   | ui.relic | -20.14 | -20.35 | -20.48 | -20.0 (levels) |
   | ui.select | -27.0 | -27.01 | -27.02 | -27.0 (levels) |
   | ui.tech | -22.3 | -20.19 | -20.01 | -20.0 (levels) |
   | ui.tick | -29.93 | -30.03 | -30.04 | -30.0 (levels) |
   | ui.transition | -22.3 | -21.95 | -22.17 | -22.0 (levels) |
   | ui.turn | -20.02 | -20.01 | -20.23 | -20.0 (levels) |

2. **Swap rolls back.** The swap is two-phase (back up all live pairs incl. sets dropped
   from the definition, then place staged sets); any rename failure removes placed sets
   and restores every backup, and backups are deleted only after the whole swap succeeds.
   `_restore_interrupted_swap()` runs before anything else in a build (missing live folder
   -> restore backup; live folder present -> delete stale backup). Tests: failing second
   placement rename restores both live sets byte-identical; a leftover backup is restored
   even when the build that follows is refused.
3. **Game vs preview waiting.** `playBattleSound` no longer waits: while the candidate
   list is loading it falls back to the current sound at once (and always via
   `safePlayCurrent`). Only `playBattleSetSound` (page previews) waits; several clicks
   while waiting collapse to one playback of the latest choice (sequence token), and mute
   is re-checked after the wait. Tests: game fallback-at-once (no late candidate playback),
   preview without preload, two quick previews -> one playback of the latest, mute-during-
   wait -> silence, failed manifest -> current sound once.
4. **Resume really resumes.** Validators (ETag/Last-Modified/total sidecar) are written
   when the download starts, before streaming. Lifecycle test: first run is interrupted
   mid-stream (partial + matching sidecar survive), second run sends `Range: bytes=5-`
   and completes to the exact full content.
5. **Cap/disk checks without Content-Range.** Total falls back to `Content-Length` on a
   200 probe answer (cap and disk checks apply before downloading), and bytes are counted
   while streaming (unknown-total oversize aborts and deletes the partial). Tests for both.
6. **"Reload sounds" button** on /dev/sounds: refetches the audio manifest
   (`refreshAudioManifest`), drops cached UI buffers and battle candidate/sample caches
   (`refreshUiSounds`/`refreshBattleSounds`), so a rebuilt set shows and plays fresh from
   the already-open page. Note on the page: *"For a running game tab, a page refresh is
   enough."* Test: C3 built after page load becomes activatable via the button.
7. Sets no longer in the definition are removed by the swap (backed up, then dropped);
   the candidate list (`build_manifest`) ignores dot-folders (`.sets-build-tmp` etc.),
   covered by the manifest test; the Candidates section no longer claims "none prepared"
   when only built sets exist.
8. `safePlayCurrent` is passed on every async fallback path in `playBattleSound`; peaks are
   labelled by kind in the report (`true peak` from loudnorm, `sample peak` for the
   volumedetect fallback); the shipped library is measured exactly once per build (targets
   computed up front and reused in the report).

### Attempt 3 QA (real output)

- `uv run pytest -q tests/test_ui_sounds_script.py tests/test_battle_sounds.py
  tests/test_audio.py tests/test_tickets.py` -> **88 passed**.
- `uv run ruff check` (script + 3 test files) -> **No issues found**;
  `uv run mypy scripts/ui_sounds.py tests/test_ui_sounds_script.py` ->
  **Success: no issues found**.
- `npx tsc --noEmit -p tsconfig.app.json` -> clean; `npx eslint src/shared/audio
  src/domains/battle src/pages` -> clean.
- `npx vitest --run src/shared/audio src/domains/battle src/pages` -> **69 files,
  771 tests passed** (also rerun green after the anti-vacuity restore; DevFxPage and
  DevSoundsPage were additionally run alone - all green, 99 tests across the targeted set).
- Licence check: `git status --porcelain` shows no `ui_candidates`/Sonniss path;
  `git ls-files assets/extra/sfx/ui_candidates` empty; `git check-ignore -v` confirms
  `.gitignore:77` for set packs, `set-loudness.json` and `raw/`.
- Skipped: full backend suite / `tests/engine` (ticket QA is targeted).

### Attempt 3 anti-vacuity

Temporarily disabled by editing only my own files (loop-measure branch off, early
validator write removed, swap rollback removed, preview sequence guard removed):

- Python: **3 failed, 68 deselected** - `test_measure_file_levels_short_and_sparse_files`
  (short file gates to -inf without looping), `test_download_resume_lifecycle_after_interrupt`
  (no sidecar at start -> partial discarded, no Range sent),
  `test_swap_rolls_back_when_second_rename_fails` (no rollback in the disabled build).
- Frontend: **1 failed, 11 passed** - `two quick previews while waiting give one playback,
  of the latest choice` (both previews played without the sequence guard).
- Restored all edits; green reruns: pytest **88 passed**, targeted vitest **99 passed**,
  full ticket vitest **771 passed**, tsc/eslint/ruff/mypy clean, sets rebuilt and
  re-measured (table above).

### Closing note (orchestrator)

Both reviews APPROVE after Attempt 3. For T-0854: the source table of Attempt 1 is out of date for `notify` C1 (now Ting
Coins), `mechPowerDown` C1 (now Bass Fast 16) and `flak` (extra burst layers); the local `sets.json` is the valid record.
C1 `flak` and C1 `tech` stay about 2.3 dB quieter than C2 / C3. Three files overshoot 0 dBFS by at most 0.2 dB.
