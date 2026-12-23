---
id: T-0278
title: Record the trailer's AI bots and PAX 1.0 shots (40-43) and the opening cards
status: done
owner: orchestrator
scope: frontend
created: 2026-12-09
---

## Goal

Act 4 (AI bots) and act 5 (PAX 1.0) of `docs/trailer/SCENARIUSZ.md` v3 have their footage: the setup
wizard filling with bot seats (40), a table of six bots playing on their own (41), the PAX 1.0 switch
(42) and PAX components changing in place in the Components library (43). The opening credit cards L1
and L2 carry the studio and SKN lines the user asked for.

## Context

- Binding rules: `docs/trailer/RULES.md`; script: `docs/trailer/SCENARIUSZ.md` v3 (approved 2026-12-09).
- Recorder and map camera: T-0264 (`frontend/trailer/live/gpuCapture.ts`, `live/camera.ts`).
- Bots play only when the server runs its bot loop (`create_app(bots=True)`, `src/api/bot_runner.py`);
  difficulties come from `assets/config/engine_config.json`.
- PAX numbers: `assets/config/pax.json`, `assets/data/units/`.

## Steps

1. `scripts/e2e_server.py`: `--bots` and `--bot-workers` (default 2); the trailer config passes `--bots`.
2. `frontend/trailer/fixtures/table.ts`: `prepareTable(..., { bots: true })` makes every seat a bot.
3. `frontend/trailer/live/camera.ts`: interface camera `focusOn` / `relaxFocus` / `clearFocus` (a
   transform on `body`, compositor easing, sharp at rest) and `pinOnScreen` / `unpin` (keeps a card in
   place while the content around it grows).
4. `frontend/trailer/cinema.trailer.ts`: shot 41 scene; `SHOT=setup` (40, 42) and `SHOT=library` (43)
   multi-take tests on the start page.
5. `frontend/trailer/live/gpuCapture.ts`: record to Matroska and remux to MP4 at the stop; wait for the
   encoder while it progresses, kill only after 15 s without progress.
6. `+frontend/trailer/openingCards.mjs`: L1 and L2 built by ffmpeg alone.

## Done when

- `trailer-out/40-bot-setup`, `41-bots-live`, `42-pax-switch`, `43-pax-{spacedock,infantry,decks,tyrant}`
  and `L1-studio`, `L2-skn` exist at 2560x1440, 60 fps, BT.709 limited range, reviewed on contact sheets.
- No take is lost when the encoder falls behind (MKV first).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.node.json
npx eslint trailer
```

```bash
uv run ruff check scripts/e2e_server.py
uv run mypy scripts/e2e_server.py
```

## Out of scope

- The remaining gameplay shots (12, 34, 35, 14, 36, 18, T1), title cards T1-T12, SFX and the DaVinci
  timeline: next blocks (`docs/handoff/TRAILER.md`).

## Result

Recorded and reviewed (contact sheets):

- 40 bot setup: "Solo vs bots", then the camera walks seats 2-6 while each gets HARD and a personality,
  then eases back to the whole table (15 s).
- 42 PAX switch: push-in to the setup's PAX 1.0 tile (scoped to "Game settings": the main menu behind the
  wizard has its own tile), the switch turns on, the Shard of the Throne copies appear (7.7 s).
- 43 library, four takes: Space Dock II and Infantry II flip from the official card to PAX in place (the
  scroll is pinned so only the card changes); the deck counts jump (Agendas 50 → 60, Relics 23 → 30);
  Tyrant's Lament at 3.4x, sharp. SCENARIUSZ's relic callout corrected to 30 (28 + 2 Shard copies at the
  default of 3), which is what the library shows.
- L1/L2: logo, then *a project by* / STUDIO ADEPTUS RETARDES and *co-financed by* / SKN JUGOSŁAWIA
  (Handel Gothic over Ambroise Firmin, gold gradient), 2.5 s each. The SKN emblem file is 250x270, so it
  stays small; a larger file from the user would help.
- 41 bots live: two takes lost before the fixes (the bot pool took every core but one, the encoder fell
  behind, the stop killed ffmpeg and the MP4 had no index). Fixed by the MKV recording, the progress
  watchdog and `--bot-workers 2`. The retake survived although ffmpeg was killed at the stop (102.9 s,
  encoder 48 s behind, 53 page long tasks over 200 ms), so the MKV fallback works. The picture is not
  usable yet: every seat holds all 8 strategy cards (`prepareTable`), so the bots spend the take on
  strategic actions and "follow the secondary?" windows cover the board; no fleet move or combat is in
  frame. Follow-up in `docs/handoff/TRAILER.md` (one card per seat, decision windows hidden).

QA: `tsc -p tsconfig.node.json` and `eslint trailer` clean; `ruff` and `mypy scripts/e2e_server.py` clean.

### Anti-vacuity

No unit test: the harness drives a real window, GPU and bot server. Each fix was checked against the take
that failed before it (wrong PAX tile framed, Tyrant's Lament off-centre, lost 41 takes).

### Closed 2026-12-23

Closed without further work (queue clean-up, user decision 2026-12-23). The trailer has been stopped since 2026-12-10 and
its footage shows the game screen from before T-0867. The code in `frontend/trailer/` and `docs/trailer/` stays. When the
user returns to the trailer, one new ticket starts from `docs/handoff/TRAILER.md`.
