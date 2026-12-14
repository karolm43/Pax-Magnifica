---
id: T-0524
title: Visual review of menu, lobby, picker and scene windows (exploration first) at 1366 and 1920
status: done
owner: orchestrator
scope: docs
created: 2026-12-14
---

## Goal

Turn the user's "ugly and not centred" report into a concrete, numbered findings list with screenshots: main menu,
lobby browser, lobby room, faction picker, codex, and the scene windows (exploration, relic reveal, production,
invasion, battle, agenda, technology). The director writes the fix tickets for the main menu and the remaining
scenes from this list.

## Context

- T-0523 adds `npm run e2e:shell` (pre-game screens) and a `centred` check in the window sweep sidecars.
- Window sweep: `npm run e2e:windows` with `AUDIT_ONLY=<tokens>` narrowing (`frontend/e2e/audit/windows.audit.ts:35`);
  shots in `fuzz_reports/windows/shots/`.
- Previous review format: `docs/audit/2026-12-13/WINDOWS_VERIFY.md` (findings table: id, screen, viewport, what is wrong,
  file hint). Eye review by Muse Ember workers, Opus verification of every finding (same as T-0459).
- Known code facts to verify in the pictures (2026-12-14 investigation):
  - exploration panel is centred by `place-items: center` but has no banner/top-bar clearance and its stage grid is
    left-weighted (`frontend/src/domains/exploration/ExplorationOverlay.module.css:6-12,34-41,151-156`);
  - relic reveal hard-codes `z-index: 3300` (`frontend/src/domains/relics/RelicReveal.module.css:14-22`);
  - main menu: right-anchored hero (`frontend/src/pages/MainMenu.module.css:25-33,64-75`), `.nav{margin-right:-20px}`
    (`:176`), `.below` has no max width (`:321-333`), profile chip sits top-left while `MainMenu.tsx:99` says top-right;
  - faction picker: 240 px stage + 150 px lore slot + summary = three nested scroll areas
    (`frontend/src/domains/setup/room/FactionPickerModal.module.css:212-241`), lore auto-shrinks to 12 px
    (`frontend/src/domains/setup/FactionBackdrop.tsx:407-443`). The picker is replaced by T-0525..T-0528; record its
    state only as the "before" picture.

## Steps

1. Run `npm run e2e:shell` (CPU alone).
2. Run the narrowed sweep `AUDIT_ONLY=exploration,relic,production,invasion,agenda,technology npm run e2e:windows`
   (CPU alone).
3. Eye review of every shot (Muse Ember), Opus verification of each finding; group by screen.
4. `+docs/audit/2026-12-14/SHELL_REVIEW.md` - findings table (id `SH-nn`, screen, viewport, what is wrong, `dx`/`dy` if
   measured, file hint), plus a short "main menu" section with what to change. Link the gallery paths.

## Done when

- `docs/audit/2026-12-14/SHELL_REVIEW.md` exists with verified findings for every screen listed in Goal at both widths.
- The director has the list to write the menu ticket and the remaining scene-shell migrations.

## QA

```bash
cd frontend
npm run e2e:shell
```

## Out of scope

- Any code fix.
- The full 537-save window sweep.

## Result

- `npm run e2e:shell` 6/6 (12 shots, 0 automated findings); narrowed sweep
  `AUDIT_ONLY=exploration,relic,production,invasion,agenda,technology` 117/117 (222 shots).
- Report `docs/audit/2026-12-14/SHELL_REVIEW.md`: SH-01..30 (pre-game), SC-01..19 and AG-01..30 (scenes/windows),
  main-menu change list, 7 patterns for the director. Three Muse Ember eye reviews; Opus verified a sample on the
  images (column V), rejected AG-01 and AG-04 and one wrong dx (AG-06).
- Gaps: no exploration / relic reveal scene in the save corpus (not photographed); hand-dock findings taken while
  T-0520 was in progress - re-check after it lands.
