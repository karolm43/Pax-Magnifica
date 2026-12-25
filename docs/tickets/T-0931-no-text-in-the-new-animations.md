---
id: T-0931
title: No text in the animations drawn in T-0148
status: done
owner: designer
scope: frontend
created: 2026-12-25
---

## Goal

The animations of T-0148 tell what happens by the picture alone. No word, number or caption is drawn in them.

## Context

- The user (2026-12-25, after the merge of T-0148): "uwaga dla astry niech nie daje tekstu w animacjach". Everything else of T-0148 was accepted and stays as it is. It is a rule for every later animation too.
- The full artistic freedom of T-0148 goes on; this is the one limit the user has set.
- Text that is drawn today:
  - `frontend/src/shared/ui/SignatureMarks/SignatureMarks.tsx`: `:1421-1422` (AVERNUS, Planet arrives), `:1461-1462` (planet name, Terraformed, +1 res, +1 inf), `:1849` (Custodia Vigilia, Gained exhausted), `:1872` (2 tokens returned, Turn ends), `:1917` (Eidolon Maximum);
  - `frontend/src/domains/map/components/layers/MahactFxMarks.tsx`: `:100` (count of a stack), `:128` (NO RETREAT and its plate);
  - `frontend/src/domains/game-shell/components/KeyMoments/CardSignature.tsx:111`: title and caption under every card signature.
- What happened is still told in words outside the animation: the notice and Activity.
- The words printed on a real card (`PromissoryNote` for the two pacts) belong to the card and stay.

## Steps

1. Take the drawn text out of the places above and look for others in the diff of T-0148 (merge `2ee8246f`). Where the picture then says too little, let the picture say it: colour of the player, faction symbol, the trade goods, votes or tokens themselves. That is your choice.
2. The name for screen readers (`role="status"`, `aria-label`) stays, it is not visible.
3. The Silver Flame and Shard of the Throne: gain and loss, 10 and any other roll can still be told apart without words, also with reduced motion.
4. `docs/rules/R64.md` 64.4 and 64.5 and `docs/ANIMATIONS_LORE.md`: rows that promise a name, a caption or a seal with words say what is drawn now.
5. Tests that look for the visible text look for the accessible name or the drawn element; a guard test: the drawings of these signatures contain no `<text>` element and `CardSignature` renders no visible words of its own.
6. `/dev/fx` keeps its labels outside the stage.

## Done when

- No animation of T-0148 draws a word or a number, on the map, in the battle or on a card.
- Every one of them still shows what happened, and the user accepts it at `/dev/fx`.
- `## Result` has `### Anti-vacuity` for the guard.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/game-shell/components/KeyMoments
npx vitest --run src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/game-shell/components/KeyMoments src/domains/battle src/pages/DevFxPage src/styles
```

## Out of scope

- The captions of older scenes (heroes, Stellar Converter, wormhole tokens), which were accepted before.
- Timing, motion and look of what is not text.

## Progress

- Start 2026-12-25 13:22 CET. Audit T-0148's merge and render paths, then run the new drawing guard against the accepted originals.
- Compared `2ee8246f` with its second parent. Found the listed captions, plus a zero traced as a path at `CardSignature.tsx:78`. `SignatureMarks.tsx:1860` also hides both recalled tokens in reduced motion. Guards in `SignatureMarks.test.tsx:22`, `MahactFxMarks.test.tsx:33`, `CardSignature.test.tsx:12`. Next: red run.
- All 18 red, including the eight HTML captions. For SVGs, report element counts rather than asking Vitest to print the SVG text object (TypeError); confirm red before editing the marks.
- Six SVG fixtures showed 1–2 text elements each. Removed the plates and unused planet-name prop (`HeroFxMarks.tsx:1082`), kept recall tokens in reduced motion and replaced stack counts with a following hull (`MahactFxMarks.tsx:99`). Next: one still per finished map effect, then card art and docs.
- Checked the six map stills. `CardSignature.tsx:17,97-134` now shows the lead pilot, a victory star, a vacated throne on transfer and a broken hex on purge. Removed the caption row, preserved accessible names and the real pacts. Lowered five baseline entries. The edit including R64 and lore was denied; isolate the docs issue. Next: tsc, lint, Vitest with extra timeout under load, then card stills.
- tsc and ESLint green. Verified both pact stills: only the real note carries print. The editor separately denied `docs/rules/R64.md` and `docs/ANIMATIONS_LORE.md`. Prepared text below for an authorized editor. Next: remaining six card stills, Vitest result, check the two demo routes.
- Checked the remaining six card stills and HTTP 200 on `/game`, `/dev/fx` and backend `/api/public/game/local/web-data` (five done, red to finish scoring). All 15 stills across both tickets are 2560×1440. Chromium closed; detached demo left running. Next: record Vitest and hand over for user acceptance.
- End 2026-12-25 13:33 CET. Vitest green, diff check clean. Await user acceptance and documentation handoff before reviews.

### Documentation handoff (edit permission denied)

`docs/rules/R64.md` §64.4 hero table: add `mahacthero` / Benediction — force the fleets into combat / A raised hand draws the displaced player's surviving ships along three command lines. A trailing hull indicates a stack. Six blades close around the destination, cutting off retreat.

§64.5 opening: **No text in new animations** (user decision 2026-12-25, T-0931). Draw no words, numbers or captions, including numerals outlined as paths. Preserve the print on actual cards, accessible names and the separate notice and Activity entry. The preview labels stay outside the stage.

Replacement drawing cells for §64.5 and the corresponding lore rows (`docs/ANIMATIONS_LORE.md:237,279,419,491,493`, including the above Benediction description):

- Terraform (`terraces`): A survey ring encloses the planet. The crust rises, water floods the disc and green continents settle.
- Stellar Genesis (`avernus`): Plasma condenses into a rim-lit world at the actual token centre on placement or relocation.
- Dark Pact (`darkPact`): Two trade goods separate from the note, one per partner, only on the bonus.
- Custodia Vigilia (`vigilia`): Sensor towers rise over Mecatol and the blast doors close beneath them.
- Telepathic (`telepathic`): The lead pilot and two wingmates stamp the strategy card in formation (`cardLore.ts:517`).
- Yin Ascendant (`alliance`): Two identical halves meet to form one shield.
- Shard of the Throne (`shard`): The fragment seats in a golden throne beside a victory star. An empty throne points to it only on transfer.
- The Silver Flame (`silver`): A cold flame blooms around a laurel-framed victory star on 10 or a shattered home hex otherwise. No second die.

## Result

- `SignatureMarks.tsx`, `FieldArt.module.css`, `HeroFxMarks.tsx`, `MahactFxMarks.tsx`, `MahactFx.module.css`, `CardSignature.tsx` and its CSS: removed visible captions, plates and numerals. No change to timings, the accessible names, notice, Activity, or card print. Lowered `rawColourBaseline.json`.
- Guards in `SignatureMarks.test.tsx`, `MahactFxMarks.test.tsx` and `CardSignature.test.tsx`. tsc and ESLint passed. Vitest: 1,265/1,265 across 109 files (`--maxWorkers=3 --testTimeout=30000`; jsdom printed two non-failing canvas warnings). No Playwright, build or backend suite by request. **Documentation pending:** editor access denied on both non-ticket docs; replacement cells above for the orchestrator.
- Open http://127.0.0.1:5323/dev/fx, select the name in Animations and press Play. Stills: `frontend/test-results/T-0931/`, one per affected animation. The gallery keeps its own labels outside the stage.
- Benediction: a second hull trails a stack and the six blades trap the fleet. Stellar Genesis: the plasma ring cools around Avernus. Terraform: water and coasts settle inside the survey ring. I.I.H.Q. Modernization: the tower array rises behind blast doors. Il Na Viroset: two tokens meet and lift away. Absolute Synergy: four plates join around one mech; on Return the green card slides away.
- Dark Pact splits a coin pair; Blood Pact raises four standards. Telepathic puts one pilot ahead of the squadron. Yin Ascendant joins two shield halves. Obsidian draws or withdraws a face-down card behind the blade. Shard and Silver Flame share a victory star; transfer adds a vacated throne, and a failed roll breaks the home hex instead.

### Anti-vacuity

Before the production edits, the five shared glyphs and Benediction rendered one or two SVG text elements apiece, all eight card recipes leaked captions into `textContent` and all four outcome fixtures lacked their pictorial cues (18 red). All 18 passed with the changes.
