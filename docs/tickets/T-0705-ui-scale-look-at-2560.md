---
id: T-0705
title: Designer pass - the whole UI judged at 2560x1440 with the new UI scale, plus the Settings slider look
status: open
owner: designer
scope: frontend
created: 2026-12-18
---

## Goal

At the user's screen, 2560x1440 (auto UI scale 1.33x after T-0703), the main menu, lobby and in-game HUD look
deliberate and balanced. Nothing is cramped, blurry, oversized or misaligned. The "UI scale" slider in
Settings -> Display looks like the rest of the design system. 1920x1080 and 1366x768 still hold.

## Context

- Decisions: `docs/UI_DECISIONS.md` "Screen size and UI scale (2026-12-18)" (T-0702). 2560x1440 is the
  **primary viewport**. Judge it first, then check 1920x1080 and 1366x768 (auto 0.85x).
- Mechanism (T-0703): CSS `zoom` on `<html>` plus a `--ui-scale` variable. The map keeps its own zoom. Raster
  art (portraits, card art, unit sprites) is now drawn 1.33x at 2560, so watch for blurry raster assets where a
  larger source exists in `frontend/public/**`.
- Slider today: a native range input added by T-0703 in
  `frontend/src/domains/settings/components/SettingsModal.tsx` (Display tab). There is no DS Slider primitive
  (`frontend/src/ds/index.ts`). The other native ranges are `shared/audio/AudioSettingsPanel.tsx:32-33` and
  `GameEventPanel.tsx:306-307`. If the designer creates a DS primitive, it should serve all three.
- Constraints: `frontend/src/ds/STYLE.md`, the 12 px floor (`styles/minFontSize.test.ts`), stacking only from
  `frontend/src/styles/zIndexVariables.css`, the window layout rule (reaction banner slot on top, nothing covers
  `--map-viewport-top`), and ARIA-role tests (the slider stays `role="slider"` named "UI scale").
- Designer authority (QUEUE.md "Designer authority"): look only. No change to the scale formula, the store or
  the positioning helpers. If a position bug shows up, record it in `## Result` for a builder.
- Parallel lane: LORE-1 owns `frontend/src/entities/lore/**`. Do not touch it.

## Steps

1. Baseline shots at 2560x1440, 1920x1080 and 1366x768: main menu, lobby, game setup, in-game HUD (top bar,
   turn panel, hand dock, activity rail, a decision window, battle window, Settings modal).
2. Visual fixes the shots call for, at 2560 first.
3. Bring the Settings "UI scale" slider up to the DS look (and the other native ranges if a shared primitive is
   made).
4. Update any vitest/e2e selector the change touches.
5. Verification shots at the same three viewports plus 2560 with the slider at 150%. List them in `## Result`.

## Done when

- Before/after shots at 2560x1440 for each surface in step 1, reviewed by the user.
- No regression at 1920x1080 and 1366x768.
- The slider uses the DS look and is still found by `getByRole("slider", { name: /UI scale/i })`.
- tsc, eslint, vitest and the build are green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src/ds src/domains/settings src/styles src/shared
npm run build
```

## Out of scope

- Scale logic, store, layout viewport helpers (T-0703).
- e2e sweep viewports (T-0704).
- `frontend/src/entities/lore/**`.
