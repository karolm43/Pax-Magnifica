# Handoff: trailer (2026-12-09)

**Stopped by the user 2026-12-10; T-0250, T-0264 and T-0278 closed 2026-12-23.** The footage shows the game screen from before
T-0867, so a return to the trailer starts with one new ticket and new takes.

The trailer has its own handoff; `docs/handoff/ACTIVE.md` belongs to the parallel bug-fix work (user
decision 2026-12-09). Start a new session from this file plus `docs/trailer/RULES.md` and
`docs/trailer/SCENARIUSZ.md`. Trailer work stays on Opus (user decision 2026-12-08).

## Decisions (user, 2026-12-09)

- `docs/trailer/RULES.md` binds all trailer work: real-time GPU capture only, a 3:00-4:30 showcase with
  AI bots and PAX 1.0 as their own acts, title cards between cuts (never subtitles over UI), new music,
  game SFX in the mix, no clutter in frame.
- Opus records every shot; the user does not run OBS.
- The trailer must stay editable in DaVinci Resolve: separate clips, title cards with alpha, music and SFX
  on their own tracks, an FCPXML timeline. The website address on the last card is added by the user.
- Script v3 and the music arc are approved (`SCENARIUSZ.md`). The trailer is internal to the group, so
  the soundtrack licences are not a blocker (only Scott Buckley is CC-BY).
- Opening cards: *a project by* / STUDIO ADEPTUS RETARDES, *co-financed by* / SKN JUGOSŁAWIA, in English
  like the other cards (one-line change in `openingCards.mjs` if the user wants Polish).

## Done

- Recorder (T-0264): `frontend/trailer/live/gpuCapture.ts`. Headed Chromium fullscreen at 2560x1440 (CSS
  1920x1080 at scale 4/3), ffmpeg `gfxcapture` → `hwdownload,format=bgra` → `h264_amf`, 60 fps CFR,
  BT.709 limited range tagged correctly, a one-pixel heartbeat (a still window sends no frames), MKV
  while recording then remux to MP4, a progress watchdog at the stop. Sidecar JSON per clip: `marks`
  (clip-time moments), `stalls` (page long tasks: where the picture can freeze), `maxLagMs`, `killed`.
- Cameras (`frontend/trailer/live/camera.ts`): map moves set `zoomLevel` once (behind a cover) and play
  the motion on the compositor (`armCamera`/`playCamera`; a per-frame zoom tween re-renders the map at
  93 ms a frame); `placeGalaxy` centres the whole galaxy; interface shots use `focusOn` / `relaxFocus` /
  `pinOnScreen` on `body`.
- Recorded clips in `trailer-out/` (git-ignored), all 2560x1440 60 fps with 2 s handles:
  04 galaxy, 05-10 portraits, 16 battle, 20-24 heroes, 25 Orchestra, 26 Stellar Converter, 27 council,
  29 victory (T-0264); 40 bot setup, 42 PAX switch, 43 PAX library x4, L1, L2 (T-0278). 41 bots live
  is recorded but not usable (next step 1).
- Clean frames: seat names (`fixtures/names.ts`, no more "Player p1/p6"), hover off during takes,
  `BATTLE_CSS`, `COUNCIL_CSS`, `ORCHESTRA_CSS` (the Obsidian's hairline marionette strings hidden in the
  recording only), portraits warmed before the takes and given the full frame height.
- Script v3 (T-0265, done): 4:13 on the approved arc. Music: `frontend/trailer/music-arc.ps1` →
  `trailer-out/music/arc-v3-preview.wav`; beat map `trailer-out/music/music_map.json` from
  `frontend/trailer/music_map.py` (run with `uv run --no-project --with librosa --with soundfile`).

## Next, in order

1. Redo 41 (bots live). The last take survived a killed ffmpeg (MKV fallback, 102.9 s) but shows the
   wrong thing: `prepareTable` hands every seat all 8 strategy cards, so the bots play strategic actions
   and "Strategy card - secondary ability" windows cover the board; no fleet move or combat. Fix in the
   fixture/scene: one strategy card per seat for the bot table (or none left to play), hide decision
   windows (`[role="dialog"]`) in this shot, and keep `--bot-workers 2` (with every core the encoder
   fell 48 s behind). Goal: fleets moving, a technology researched, a combat.
2. The missing gameplay shots, one fixture + one scene each in `frontend/trailer/cinema.trailer.ts`:
   12 strategy card pick, 34 tech tree (`TechnologyOverlay`, a path lighting up), 35 production, 14 the
   Muaat armada flight (the move already exists in the battle fixture), 36 exploration + relic,
   18 invasion, T1 the app's start screen with the warp and logo. Budget ~30 min each with one review
   round on contact sheets.
3. Title cards T1-T12 as ProRes 4444 clips with alpha, built by ffmpeg like `openingCards.mjs`
   (copy table in `SCENARIUSZ.md`).
4. SFX on their own tracks (cue table in `SCENARIUSZ.md`), then rebuild `frontend/trailer/davinci.mjs`
   on the v3 timeline: every cut snapped to `music_map.json`, V1 shots, V2 cards, A1 music, A2+ SFX;
   plus a flattened preview.

Commands (from `frontend/`; the take puts Chromium fullscreen, keep hands off the mouse):

```powershell
$env:KIND="cinema"; $env:SHOT="20"; npm run trailer:capture      # one map shot
$env:KIND="cinema"; $env:SHOT="setup"; npm run trailer:capture   # 40 + 42
$env:KIND="cinema"; $env:SHOT="library"; npm run trailer:capture # 43 (four takes)
$env:KIND="cinema"; $env:SHOT="portraits"; npm run trailer:capture
node trailer/openingCards.mjs
```

Review each clip on a contact sheet before it goes on the timeline:
`ffmpeg -i <clip> -vf "fps=1,scale=480:-1,tile=4x4" -frames:v 1 sheet.png`.

## Open

- Two hitches inside the game, not the recorder: the hero portrait's first second (~14 fps while the
  scene mounts) and the board effect's first half second; the edit cuts around them (user decision
  2026-12-09). A frontend performance ticket can fix them later.
- The council clip leaves an empty band where the ballot was; crop or punch in during the edit.
- The SKN emblem source is 250x270 px; ask the user for a larger file.
- The outro after the final hit runs 12.4 s (cards under the music's fade), over the 10 s target.
- Retired code still in the tree: `live/frameClock.ts` (frame stepping) and `live/capture.ts`'s CDP
  screencast are banned by RULES; `capture.ts` still provides helpers (`installCaptureCss`,
  `saveStills`, `ffprobe`). `captions.mjs`, `edit.mjs`, `media.mjs`, `logos.mjs`, `timeline.mjs` belong
  to v2 and get replaced in step 4.

## Files

`docs/trailer/{RULES.md,SCENARIUSZ.md,NAGRYWANIE.md}` · `docs/tickets/T-0250, T-0251, T-0264, T-0265,
T-0278` · `frontend/trailer/**` · `scripts/e2e_server.py` (`--bots`, `--bot-workers`) ·
`frontend/src/styles/cleanView.css`, `frontend/src/domains/map/components/PlayerStatsArea.tsx`,
`frontend/src/domains/effects/BoardEffectsZone.tsx` (+ test): `data-board-hud` and the cinema view.
