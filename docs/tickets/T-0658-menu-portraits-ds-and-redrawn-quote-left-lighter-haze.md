---
id: T-0658
title: Main menu transmission - frame Discordant Stars and redrawn portraits, centre quote under faction, shorten right fade
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

In the main-menu transmission every faction portrait sits like the others (same figure size, left edge flush with
the screen, bottom anchored, nothing cropped at the top): the Discordant Stars portraits added on 2026-12-15/16 and
the three redrawn base portraits (Yin, Barony of Letnev, Emirates of Hacan). Centre the quote under the faction
and shorten the portrait's right fade so more of the art stays sharp.

## Context

- User decision 2026-12-16 (supersedes the left shift below): centre the quote under the faction, relative to
  the visible portrait. If per-channel silhouette centres would jump during rotation, use the most stable
  option (e.g. the shared portrait box) per UI principle (f) and explain in Result. Keep the edge padding,
  menu clearance, centred <=1100px strip and shorter right fade.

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
3. `frontend/src/pages/home/Transmission.module.css` - quote block centred under the faction; shorter right-edge fade on the
   portrait mask.

## Done when

- Every listed channel has a framing row from the silhouette measurement (silhouette ~92% of hero height, left edge
  flush, top not cropped); the coverage test fails if a DS channel loses its row.
- Quote block centred under the faction without horizontal jumps, readable, no overlap with the menu column.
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

## Progress

- Measured all 38 PNGs at alpha >128 against `Transmission.module.css:69-82` (94%, contain, left bottom). Yin and Letnev start at 166/864 and 126/864; Hacan needs 0.987 scale. Ghoti, Mortheus and Zelian have transparent bottom margins to compensate. Axis unchanged. Next: table, tests, mask and overlay, then isolated screenshots (:8165/:5365; :8100/:5273 occupied).
- Table and tests implemented (`portraitFraming.ts:49`, `portraitFraming.test.ts:91`, `Transmission.test.tsx:651`); `Transmission.module.css:86,192` now fades from 72% and shifts by 4vw within the clamp. Next: QA and Playwright inspection.
- TypeScript and ESLint clean. First Vitest run 225/226: old overlay position asserted at `Transmission.test.tsx:272`; updated it and added a fade check at :296. Next: rerun failed suite, inspect PAX sweep and run shell audit.
- Vitest 226/226 green. `e2e/audit/shell.audit.ts:38` also hardcodes the busy frontend port; run an isolated temporary copy of the audit with both URLs redirected to :8166/:5366 and separate output.
- Reviewed 76 PAX screenshots: top clear and no seam, overlay x=12/14.06px at 1366/1920. Muaat's core touches the first line at 1920, so added tight glyph shadow (`Transmission.module.css:345`). Next: verify contrast on targeted final shots and record shell audit.
- Re-shot all 38 channels at both sizes with the final shadow and checked the Muaat crop. Shooter ports :8165/:5365 released; `git diff --check` clean. Shell audit result pending.
- Revised decision: silhouette centres span x=253..511 at 1920 (Winnu..Zelian), so per-channel positioning would jump 258px. `Transmission.module.css:35,69,190,225` uses a shared centre bounded by the drift wrapper and subtracts half the actual responsive quote width. Next: repeat screenshots and QA.
- Revised QA: tsc + ESLint green, Vitest 226 passed. Re-shot 40 PAX channels at both sizes; overlay centre stable at 269.41/378.86px, strip 550px at 1100. Initial isolated audit passed 22/22, zero findings; post-centring audit timed out at 600s. Resumed with :8100/:5273 free; next run with extended timeout. `BootOpening.tsx` is unrelated and untouched.
- Final shell audit passed (22 screens, 66 shots, 0 findings). Reviewed the centred desktop shots and quote crops; ready for review.

## Result

- `frontend/src/pages/home/portraitFraming.ts` and `portraitFraming.test.ts`: measured 34 DS portraits plus Yin, Letnev, Hacan and Muaat. Axis still matches; Hacan now has an explicit row. Tests cover every quoted base/DS channel and check visible left insets.
- `Transmission.module.css` and `Transmission.test.tsx` in the same folder: centre the lower caption on the shared portrait frame, with responsive width and edge/menu clamps. Per-channel silhouette centres would jump by up to 258px at 1080p (Winnu 253px, Zelian 511px), so principle (f) favours one stable centre. Across 40 channels the measured centre stayed at x=269.41 at 1366 and x=378.86 at 1920; right edges 491.41 and 638.86 remain clear of the menu. The 1100px strip centre is x=550. Right fade runs 72–97%, preserving the seam clip. Tight text shadow keeps quotes readable on highlights.
- PAX-on inspection: `fuzz_reports/shell/shots/t0658/<id>__1366.png` (1366x768) and `<id>__1920.png` (1920x1080) for all 34 DS channels including axis, celdauri, ghoti and zelian, plus yin, letnev, hacan, muaat, sol and winnu. Selected crops: `fuzz_reports/shell/shots/t0658/centres.jpg`.
- QA in `frontend/`: `npx tsc --noEmit -p tsconfig.app.json` and `npx eslint src/pages` clean; `npx vitest --run src/pages src/styles` 226/226 across 20 files; final `npm run e2e:shell` 22/22, 66 shots, 0 findings. `git diff --check` clean. No requested checks skipped; no production import, asset or Vite changes requiring a build.
- No commit. Portrait files (including modified freesystems and untracked art) remain for the orchestrator. `BootOpening.tsx`, `GameIntro.tsx` and shared audio were not edited.

Opus shot check: OK (fuzz_reports/shell/shots/t0658/centres.jpg, yin__1920.png, zelian__1366.png): quote under the shared portrait frame, clear of the menu column; Zelian/Mirveda quote over bright art stays readable via the text shadow.
