---
id: T-0611
title: Main-menu transmission - prev/next arrows by the quote block, whole quote fades in
status: open
owner: builder
scope: frontend
created: 2026-12-15
---

## Goal

In the main-menu transmission the player can step to the previous / next faction with two small arrows next to the
quote block, and the quote appears as one soft fade instead of the word-by-word unveil.

## Context

- User request 2026-12-15 (orchestrator session, answers to two questions): "add arrows to switch faction portraits
  in the main menu"; "I don't like the quote text entrance animation". Chosen: small `‹ ›` arrows by the quote block
  (next to the faction name / speaker); a click pauses the auto-rotation for a while. The quote appears as a whole with
  a soft fade-in of about 0.6 s, no movement and no blur.
- This reverses the T-0538 "no pause / arrows" decision for the arrows only (user decision 2026-12-15). T-0608 lists
  "no pause / arrows" under kept decisions - that line is superseded by this ticket.
- Code: `frontend/src/pages/home/Transmission.tsx` (channel index `:496`, auto-advance effect `:520-530`, StrictMode
  note `:524`); `Transmission.module.css` quote words `:373` (`wordUnveil`, per-word `--d` delays), keyframes `:376`,
  author `:360`, speaker `:518`, reduced motion `:569`, `:584`.
- Must run after T-0610 (same `Transmission.tsx`, `Transmission.test.tsx`) and before T-0608 (designer restyles the
  menu; it keeps these arrows and the fade).

## Steps

1. `Transmission.tsx`: two buttons `‹` / `›` (DS button styles, accessible names "Previous faction" / "Next faction")
   placed by the quote block; click = previous / next channel (wrapping), with the same static cut as an auto change;
   after a click the auto-advance timer restarts with a longer idle (e.g. 30 s) before it resumes. Keyboard reachable.
   No sound on change unless the existing click-to-play voice path already applies.
2. Quote: drop the per-word split / `wordUnveil` stagger; the whole quote block fades in once per channel
   (~0.6 s, opacity only). Keep the author / speaker timings sensible (author right after the quote, no 2.6 s wait).
   Reduced motion: no animation.
3. Tests (`Transmission.test.tsx`, by role): next / previous change the shown faction and wrap; a click resets the
   auto-advance (fake timers); quote rendered as one text node block (no per-word spans).
4. Shots: `npm run e2e:shell` screen `menu` at 1366 and 1920 -> `fuzz_reports/shell/shots/menu__{1366,1920}.png`.

## Done when

- Arrows switch factions both ways, wrap, are keyboard reachable and pause auto-rotation; the quote fades in as a whole;
  vitest green; shots show the arrows by the quote block without overlapping the portrait or the menu.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages
```

## Out of scope

- Menu restyle (T-0608), DS factions (T-0610), portrait framing.
