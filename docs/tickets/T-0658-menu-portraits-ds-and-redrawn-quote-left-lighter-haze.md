---
id: T-0658
title: Main menu transmission - frame the new Discordant Stars portraits and the redrawn Yin / Letnev / Hacan, quote a bit to the left, shorter fade on the portrait's right edge
status: open
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

In the main-menu transmission every faction portrait sits like the others (same figure size, left edge flush with
the screen, bottom anchored, nothing cropped at the top): the Discordant Stars portraits added on 2026-12-15/16 and
the three redrawn base portraits (Yin, Barony of Letnev, Emirates of Hacan). The quote block moves a little to the
left, and the portrait's fade on its right edge is smaller so more of the art stays sharp.

## Context

- User request 2026-12-16 (in chat): "adjust the faction art position in the menu for all the new ones, from DS, and
  the redrawn Yin, Barony and Hacan - you did this before; the quote a bit to the left; smaller blur on the right".
  Clarified: the "blur" is the fade on the faction PORTRAIT, not the menu haze; one ticket. The user does not
  want before/after screenshot sets delivered to them; the designer works as usual and takes whatever shots
  they need to check their own work (T-0539 shooter method). Freeze exception granted by the user - designer
  lane, after the current item.
- Same job as T-0539 (framing formula), T-0601 (left edge flush), T-0610 (first DS channels axis / celdauri): read
  `docs/tickets/T-0539-main-menu-portraits-and-centred-quote.md` `## Progress` / `## Result` for the method -
  measure each PNG's alpha silhouette (alpha > 128), scale it to ~92% of the hero height, keep the bottom anchored
  (`y ~ -50*(scale-1)`), then shift `x` so the silhouette touches the left screen edge (T-0601), keeping the
  invariant `x - 50*(scale-1) <= 0` (`frontend/src/pages/home/portraitFraming.test.ts`); then verify the result
  on screenshots as in T-0539 (isolated servers :8100/:5273, temporary shooter outside `frontend/`).
- Framing table: `frontend/src/pages/home/portraitFraming.ts` (header comment explains the formula). Rows exist for
  33 channels incl. `axis`, `celdauri`, `letnev` (`:80`), `yin` (`:96`); `hacan` has NO row on purpose
  (`Transmission.test.tsx` asserts the neutral framing - if the redrawn hacan needs a row, update that assertion).
- Portrait files: `frontend/public/faction_portraits/*.png`. Changed on 2026-12-15/16:
  - redrawn base: `yin.png`, `letnev.png`, `hacan.png`; `muaat.png` also changed on 12-16 - re-measure it.
  - Discordant Stars channels with a quote (`frontend/src/entities/lore/dsFactionLore.ts`) and no framing row yet:
    augers, bentor, cheiran, cymiae, dihmohn, edyn, florzen, freesystems, ghemina, ghoti, gledge, khrask, kjalengard,
    kollecc, kolume, kortali, kyro, lanefir, lizho, mirveda, mortheus, mykomentori, nivyn, nokar, olradin, rohdhna,
    tnelis, vaden, vaylerian, veldyr, zealots, zelian (32); re-measure axis and celdauri (files changed 12-15).
  - 12 of these PNGs are still untracked in git (`git status frontend/public/faction_portraits`): the user's new
    art; the orchestrator commits them with this ticket.
- DS channels show only with PAX on (`frontend/src/pages/home/Transmission.tsx:95-193`, `DS_FACTION_LORE`).
- Quote block position: `frontend/src/pages/home/Transmission.module.css` `.overlay` left (clamp around the portrait
  centre, T-0539 attempt 2 `35.08svh` formula). "A bit to the left" = move the block's centre left by about 3-5% of
  the viewport width at 1920x1080; never past the left edge padding, never overlapping the menu column; the <=1100px
  strip stays centred.
- Portrait right-edge fade: `frontend/src/pages/home/Transmission.module.css:85-91` - mask
  `linear-gradient(to right, #000 52%, transparent 97%)` intersected with the bottom fade; the comment at `:96-97`
  explains why the last 3% is cut (seam measured on yin at 1920x1080). Make the right fade shorter (start it later,
  e.g. ~70-75%, and keep the seam fix); the menu column must still read cleanly over the art.

## Steps

1. Measure the listed PNGs; `frontend/src/pages/home/portraitFraming.ts` - rows for every DS channel and updated rows
   for yin, letnev, muaat, axis, celdauri (and hacan if it no longer matches neutral; then update
   `Transmission.test.tsx`); header comment gains a T-0658 paragraph.
2. `frontend/src/pages/home/portraitFraming.test.ts` - the coverage test also covers DS lore channels (derive ids from
   `DS_FACTION_LORE` the same way base channels are derived from `FACTION_LORE`); the invariant still holds.
3. `frontend/src/pages/home/Transmission.module.css` - quote block a bit to the left; shorter right-edge fade on the
   portrait mask.

## Done when

- Every listed channel has a framing row from the silhouette measurement (silhouette ~92% of hero height, left edge
  flush, top not cropped); the coverage test fails if a DS channel loses its row.
- Quote block sits left of its current position, readable, no overlap with the menu column.
- The portrait's right fade starts later; no visible seam.
- `npm run e2e:shell` 0 findings.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages src/styles
npm run e2e:shell
```

## Out of scope

- Before/after comparison sets for the user (user decision 2026-12-16); the designer's own check shots are fine.
- The right-side menu haze in `frontend/src/pages/MainMenu.module.css`.
- Portrait art itself, lore texts, the codex page, the lobby; the transmission animation (T-0601, T-0611).
