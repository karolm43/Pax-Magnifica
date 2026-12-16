---
id: T-0645
title: Milty slice card shows exactly what is in the slice - optimal R/I/flex badges with total, real tech-specialty, wormhole and legendary icons, own anomaly icons; a richer draft builder look
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

A player reads a Milty slice at a glance, like the user's reference card: slice value with an info breakdown,
"Optimal" as three coloured number badges (resources yellow, influence blue, flex purple) plus the total in
brackets, and one icon row with the real tech-specialty icons, wormhole letters, legendary marks and an icon per
anomaly type. The draft builder (creator preview + Milty draft Slices tab) stops looking plain.

## Context

- User request 2026-12-16 after T-0609: "in the draft it must be visible exactly what is there; add your own icons
  for anomalies too; the draft builder looks very plain". Reference shot (another tool's slice card, for content -
  not a look to copy): `fuzz_reports/milty_ref/user_slice_reference.png` (git-ignored).
- Current card: `frontend/src/domains/setup/creator/SliceCard.tsx` (value + breakdown tooltip, optimal line with
  "Flex N" text, feature chips with a generic triangle for every anomaly and a dot for tech specialties),
  `SliceMiniMap.tsx` (R44 shape, clickable tiles - keep), `MiltyPreview.module.css`, used by
  `MiltyPreview.tsx` and `room/milty/SlicesTab.tsx`.
- Data comes only from the slice view (`miltySettings.ts` `MiltySliceView`) and existing lookups; never hardcode
  card data. Existing icons to reuse first: tech specialty icons used by the tech tree / planet cards, wormhole
  tokens, legendary icon, `InfluenceIcon`, `/pa_resources.png`.
- User grant 2026-12-16: the designer may draw her own anomaly icons (asteroid field, gravity rift, nebula,
  supernova, entropic scar) as inline SVG components in `frontend/src/shared/ui/` or `ds/` - an exception to
  "no new assets"; no new image files.
- Designer has full authority over the look; style is `frontend/src/ds/STYLE.md` (T-0633).

## Steps

1. Optimal line: three badges R / I / flex in their colours (flex purple token) + total `(n)`; value with an info
   breakdown (keep the existing breakdown data).
2. Feature row: real tech-specialty icons, wormhole letters/tokens, legendary mark, one anomaly icon per anomaly
   type present (new inline SVG icon set), each with an accessible name and a tooltip; counts when repeated.
3. Make the card and the draft builder screens richer per STYLE.md (equal-height cards, nothing jumps on take /
   hover - UI_DECISIONS (f)); keep the R44 slice shape and clickable tiles from T-0609.
4. Tests (ARIA roles): badges show the slice's optimal numbers and total; each feature icon is named; an anomaly
   in the slice shows its own icon.
5. Shots at 1366 and 1920 of `milty-preview` and `milty-lobby-draft` (shell audit) plus a slice card crop, listed
   in `## Result`.

## Done when

- Optimal R/I/flex badges + total and the icon row (specialties, wormholes, legendaries, anomalies) visible on every
  slice card in the creator preview and the draft Slices tab, from slice data only.
- Five anomaly types each have their own named icon; no new image files.
- vitest + tsc + eslint green, `e2e:shell` Milty screens 0 findings; Opus screenshot check closes the ticket.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/shared/ui src/ds
npx vitest --run src/domains/setup src/shared/ui src/ds src/styles
npm run e2e:shell
```

## Out of scope

- Milty generation, values and settings logic (`src/api/**`, slice values); lobby room seating; in-game windows.

## Progress

- Located shared card (`SliceCard.tsx:53`, `SlicesTab.tsx:50`). `miltyView.ts:90` aliases total to weighted value; compute optimal total from its three fields instead. `milty_slices.py:679-705` already deduplicates anomaly types and other wormholes. Next: shared SVGs, icon rail and badges, then QA and screenshots.
- Implemented shared artwork (`AnomalyIcon.tsx:3`), counted feature tooltips (`SliceCard.tsx:32`), chart styling (`MiltyPreview.module.css:76`) and ARIA coverage (`MiltyPreview.test.tsx:93`). Next: run static, unit, build and Milty audit checks; inspect both sizes.
- TypeScript passed. Initial tests found duplicate accessible anomaly roles; `AnomalyIcon.tsx:52` now leaves naming to the counted wrapper. Fixed require-await at `MiltyPreview.test.tsx:113`. Next: retest and review audit output.
- ESLint and all 8 preview tests passed on rerun; remaining 59 files passed initially. Reviewed creator screenshots at 1366 and 1920: aligned headers, fixed feature rails (`MiltyPreview.module.css:190`), legible repeated-specialty count and intact clickable hexes. Saved both card crops. Next: verify finished audit JSON, draft shots and build.
- Build and Milty audit completed. Checked 18 JSON reports and both draft sizes; the fixed take/taken slot (`MiltyPreview.module.css:220`) preserves row alignment. Next: Opus visual sign-off.

## Result

- `frontend/src/domains/setup/creator/{SliceCard.tsx,MiltyPreview.module.css,MiltyPreview.test.tsx}` and `frontend/src/shared/ui/AnomalyIcon.tsx`: optimal badges and sum, value info, counted named feature tooltips, five inline anomaly marks and shared preview/draft styling. No backend, image or map changes.
- QA: app tsc and scoped ESLint passed. Vitest 59 files passed initially; the only failing file passed all 8 tests on rerun (541 tests across 60 files). Build passed with large-chunk warnings. Milty shell subset: 6 passed, 18 shots, zero failed checks, failed requests or console errors. Skipped unrelated shell and backend checks.
- Reviewed both sizes for equal-height cards, aligned headers/feature rails and matching take/taken footprints. Screenshots in `fuzz_reports/shell/shots/`:
  - 1366×768: `milty-preview__1366.png`, `milty-lobby-draft__1366.png`, `T0645-card__1366.png`.
  - 1920×1080: `milty-preview__1920.png`, `milty-lobby-draft__1920.png`, `T0645-card__1920.png`.
- Opus screenshot sign-off pending. No commit.

Orchestrator: reviewer (Muse Ember) APPROVE (vitest 541 green 3x, no flake; optimal total = R + I + flex as in core milty_slices; tech / wormhole / legendary icons reused, five inline anomaly marks). NITs: 'Legendary: A, B x2' label grammar; tech / wormhole tests check names only. Opus shot check OK (`fuzz_reports/shell/shots/{T0645-card,milty-preview,milty-lobby-draft}__{1366,1920}.png`).
