# Trailer rules

Binding for all trailer work in `frontend/trailer/` and `docs/trailer/` (user decision 2026-12-09). Where
`NAGRYWANIE.md`, `SCENARIUSZ.md`, T-0250 or T-0251 disagree with this file, this file wins.

## 1. Capture: real-time GPU recording of the live window

Two methods are banned:

- `frontend/trailer/live/frameClock.ts` (`page.clock` plus one `page.screenshot` PNG per frame). It takes
  3.5 to 34 minutes per clip.
- CDP `Page.startScreencast` (`frontend/trailer/live/capture.ts`). JPEG frames over the WebSocket fall below
  60 fps and repeat.

Record the headed Chromium window in real time, 1:1, at 60 fps, with the installed ffmpeg 9.0.2. The machine
has an AMD Radeon RX 6750 XT and a 2560x1440 60 Hz display.

- Capture with `gfxcapture` (Windows.Graphics.Capture on the browser window) or `ddagrab` (DXGI Desktop
  Duplication, with the browser in borderless or fullscreen kiosk mode).
- Encode with `h264_amf` or `hevc_amf` at high constant quality, for example
  `-rc cqp -qp_i 16 -qp_p 16 -quality quality`, 60 fps, `yuv420p`.
- Capture at native 2560x1440 (or 1920x1080) so a zoomed crop stays sharp.
- Camera pans and zooms run inside the browser while it records, on the app's own camera
  (`useAppStore` `zoomLevel` and the `[data-table-scroller]` scroll). Tweening `zoomLevel` every frame
  re-renders the whole map (93 ms per frame measured, 8 fps), so `frontend/trailer/live/camera.ts` sets the
  final zoom once, behind a cover such as the hero portrait, and plays the move as a compositor animation
  that ends exactly on that zoom (60 fps, measured 2026-12-09).
- The recorder (`frontend/trailer/live/gpuCapture.ts`) chain is `gfxcapture` → `hwdownload,format=bgra`
  → `h264_amf`. CPU colour conversion and the GPU-only filters (`scale_d3d11`, `vpp_amf`, `vsrc_amf`) were
  measured too slow or broken with this ffmpeg build.
- Nothing touches the game state while a portrait or an effect plays: one state update re-renders the table
  for up to a second and freezes the picture. The sidecar JSON lists every long task (`stalls`) in clip
  time.
- Seats get display names (`frontend/trailer/fixtures/names.ts`); a nameless seat shows "Player p1".
- ffmpeg `zoompan` (`frontend/trailer/edit.mjs`) must not upscale 1080p footage. Camera motion comes from the
  live app or from native 1440p or larger capture.
- Avoid rendering captions frame by frame through `page.screenshot()`. Build overlays with ffmpeg, ASS, a
  canvas or short pre-rendered assets.

## 2. Length and story: a full showcase, about 3:00 to 4:30

The trailer shows the whole of Custodian Engine. A 60 to 90 second teaser is not acceptable. The scope is
close to v1 (`git show 99fd78e4:docs/trailer/SCENARIUSZ.md`, ~4:46), tightened so no shot drags and
no black screen lingers.

1. Intro. Studio and credit cards at 1.5 to 2 s each, the Custodian Engine title, then a wide sweep of the
   galaxy that zooms in on Mecatol Rex.
2. Factions. A fast showcase of Muaat, Firmament (with a hint of the Obsidian), Mahact, Creuss, Letnev and
   L1Z1X.
3. Gameplay, shown so the game looks full and readable: strategy cards; the tech tree (`TechnologyOverlay`)
   with paths lighting up; production and fleets moving across the map; exploration and relics; a space
   battle with a War Sun, dreadnoughts, cruisers and fighters, rolled on the physical 3D d10s, followed by an
   invasion; the Galactic Council voting on an agenda and passing a law.
4. AI bots get their own beat. Show the wizard or lobby with bot seats (solo against bots, and humans mixed
   with bots), then live play where bots take turns, move fleets, research technology and fight with no
   human input.
5. PAX 1.0 gets its own beat as well, not one line at the end. Show the `Official` / `PAX 1.0` toggle in
   setup, then what PAX changes: reworked technologies, faction abilities and leaders, Absol agendas and
   relics, Sigma cards, the custom deck composition. A side-by-side or a fast montage of cards and tooltips
   should make it obvious how PAX lifts the weak options. Every number comes from `assets/config/pax.json`
   and `docs/WARIANTY.md`, never from memory.
6. Betrayal and the hero climax. The Blade's Orchestra (Firmament turns out to be the Obsidian); every hero
   portrait scene with its board effect (Nova Seed, Benediction, Singularity Reactor, Void Transference, Dark
   Space Navigation); Stellar Converter; the victory screen; the final title and release date.

## 3. Framing and a clean frame

- Do not film a small hex map inside 40 % black margins. Zoom the live camera (`zoomLevel`) in on the active
  systems, fleets and hero effects until ships and effects fill the frame. Only the opening galaxy shot
  starts wide, and it pushes in on Mecatol Rex.
- Known defects to fix before recording:
  - "Player p6" shows on the Obsidian reveal (`frontend/trailer/cinema.trailer.ts`, `frontend/trailer/fixtures/`).
  - A stray diagonal line in the top right corner of shot 25 (The Blade's Orchestra).
  - Council (27) and battle (16) show helper bars and buttons (`All ready`, `Clear`, `No whens`,
    `No afters`, `Skip`, `Confirm`). Hide them or frame tightly on the agenda card, the ships and the dice.
- Shots that show interface on purpose (bot setup, tech tree, PAX cards) keep it sharp and readable, with no
  tutorial tooltips or popups.
- No dead air. Shot 19 currently holds 3 s of pure black; nothing like it stays, and the outro is not
  32 seconds of static text.

## 4. Titles and typography

- No bottom-third subtitles over unit tables, council panels or a busy HUD. `frontend/trailer/captions.mjs`
  in its current form is out.
- Text goes on dedicated title cards between gameplay cuts: a dark backdrop with a light particle or light
  sweep, Handel Gothic and Ambroise Firmin in a gold metallic gradient, tracking and opacity animated. Text
  over gameplay is allowed only where the frame has empty space and no interface under it.
- Copy is short, 2 to 7 words per line, and lands on a musical hit. It sells the feeling, the bots and the
  PAX changes, for example `CHALLENGE AUTONOMOUS AI BOTS` or `PAX 1.0: REBALANCED. BUFFED. UNLEASHED.`

## 5. Music and sound effects

- The spliced Two Steps From Hell "Victory" cut (`frontend/trailer/media.mjs`) is replaced.
- Build a 3 to 4.5 minute arc: quiet mystery, rising tension, a driving showcase, a pause for the betrayal,
  a full orchestral climax, a clean outro. Use tracks from `assets/music/`, crossfaded where tempo and key
  allow, or ask the user to approve or supply a track. Candidates:
  - `Stellaris Apocalypse OST -For as Long as I Shall Live -.mp3` (114.4 s, the climax)
  - `Stellaris Utopia OST - Main Title.mp3`
  - `Bear McCreary - Admiral & Commander - Suite.mp3`
  - `Interstellar OST 22 No Time For Caution(Docking scene) by Hans Zimmer.mp3`
  - `Scott Buckley - 'Ascension' [Emotional Hybrid Orchestral CC-BY].mp3`
- Measure RMS, peaks and beat times, and put every major cut, title card and hero reveal on the music.
- Mix real game sound into the ffmpeg audio (`amix`, `adelay`): `assets/extra/sfx/battle/`
  (`warSunEnter-*.ogg`, `sunfire-*.ogg`, `plasma-*.ogg`, `sustain-*.ogg`, `explosion*.ogg`, `laser-*.ogg`) and
  `assets/extra/sfx/ui/`, so fleet arrivals, Nova Seed, Stellar Converter and the battles hit hard.

## 6. Who does what, and what is delivered

- Opus records every shot (user decision 2026-12-09). The user does not run OBS.
- The trailer stays editable in DaVinci Resolve. Deliver separate media, never one baked video: one clip per
  shot, title cards as separate clips with alpha (ProRes 4444) so they can be moved or retyped, music and each
  SFX layer on their own audio tracks, plus a timeline file (`frontend/trailer/davinci.mjs` → FCPXML) that
  places all of it on the agreed cut. A flattened `TRAILER.mp4` is only a preview.
- The website address on the final card is a placeholder; the user adds it in Resolve.

## 7. Writing

On-screen copy, docs and ticket text for the trailer go through the humanizer skill
(`.agents/skills/humanizer`). The trailer copy itself is punchy by design (section 4), so short lines and
deliberate fragments stay.
