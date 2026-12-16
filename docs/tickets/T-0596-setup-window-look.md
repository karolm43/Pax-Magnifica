---
id: T-0596
title: Look of the setup window - home panel, secret pick, and a proper Custodians + public objectives reveal
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The first screen of every game looks finished: a clear two-column layout (Your home | Secret objective), planet cards
with unit chips that read at a glance, big secret objective cards with an obvious "keep" state, a calm waiting list
with player chips. The ending is a small ceremony instead of today's plain rows: the Custodians token drops onto
Mecatol Rex, then the two Stage I objectives flip face up as real objective cards (the other eight shown as face-down
backs in two short stacks), then **Begin**. The user called the current public objectives part ugly - this replaces it.

## Context

- Behaviour from T-0594 (`GameSetupOverlay.tsx`, `HomeSetupPanel.tsx`), shell `FullscreenWindow` from `@/ds`
  (already used by the overlay, `GameSetupOverlay.tsx:18`).
- Current look: `frontend/src/domains/setup/GameSetupOverlay.module.css` (399 lines); objective rows `ObjectiveRow`
  Stage I/II (`GameSetupOverlay.tsx:475-480`), Custodians stage art `token_custodian.png` (`:427`).
- Reuse game card components (same object = same component): `SecretObjectiveCard`
  (`frontend/src/domains/cards/components/SecretObjectiveCard`), the public objective card component used by the
  objectives panel (grep `PublicObjectiveCard` / `ObjectiveCard` under `frontend/src/domains/objectives`), card backs
  `assetUrl("/player_area/cardback_public1.png")` / `public2` (`BottomHandDock/HandCard.tsx:69-76`).
- Animations: no invented dice; card flips and the token drop are allowed; respect `prefers-reduced-motion`.
- 12 px text floor; z-index only from `frontend/src/styles/zIndexVariables.css`; nothing covers the top bar.
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `GameSetupOverlay.module.css` (+ `+frontend/src/domains/setup/HomeSetupPanel.module.css`) - two-column layout,
   home panel, secret cards, waiting list.
2. Reveal sequence - token drop + card flips + face-down stacks + Begin (class hooks in `GameSetupOverlay.tsx` only).
3. Check by eye at 1366x768 and 1920x1080 for a 1-planet home (e.g. Sol), a 3-planet home (e.g. Arborec/Ghosts) and a
   tech chooser (Winnu); list what you saw in `## Result`.

## Done when

- Setup screen and reveal look finished at both sizes; tests green; no text under 12 px.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.
- The home column and the secret objective column end on the same line (no long bar left / short bar right); the
  reveal ceremony is centred.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup
npx vitest --run src/domains/setup src/styles
```

## Out of scope

- Behaviour, `GameIntro.tsx`, the lobby.

## Progress

- Done: layout, reveal ceremony, test, shots at both sizes, QA green. Next: orchestrator review.

## Result

Files (presentation only; logic, payload, `home.placementKeys` / `home.structureLimits` reads untouched):
- `frontend/src/domains/setup/GameSetupOverlay.module.css` - rewritten; dead classes from the old
  multi-stage flow removed (progress, roster, revealBox, ObjectiveRow cards).
- `frontend/src/domains/setup/HomeSetupPanel.module.css` - new; home column inside.
- `frontend/src/domains/setup/GameSetupOverlay.tsx` - one footer slot for Ready / waiting chips;
  `RevealStage` now = token landing + [Stage I pile 3] [2 x `ObjectiveDetailsCard` flipping] [Stage II pile 5].
- `frontend/src/domains/setup/HomeSetupPanel.tsx` - class hooks: planet strips, foot row, reserved problems slot.
- `frontend/src/domains/setup/GameSetupOverlay.test.tsx` - reveal asserts the 2 real objective cards and the
  "3 face down" / "5 face down" piles.

(f) checked by eye and by measured box rects at 1366x768 and 1920x1080 (Sol 1 planet, Hacan 3 planets,
Winnu tech chooser, reveal). Note: Arborec and Creuss are 1-planet homes, so Hacan is the 3-planet case.
- Home and secret columns share top and bottom in every case (e.g. Hacan 1920: both 180..882; before: 954 vs 816).
- No jumping: removing/adding infantry (a problem line appears/clears) and picking a secret moved neither
  column nor Ready by 1 px (`homeStatus` reserved slot, tabular counts, hover no longer translates the card).
  Ready -> waiting chips swap inside one reserved `footerSlot`.
- Same-kind items are one size: planet strips all 324 px, a lone 3rd planet centred under the row; both
  secret cards one height (`grid-auto-rows: 1fr`); both revealed objective cards one height; tech cards in equal cells.
- Keep state: gold frame + "Keep" tag, other candidate dimmed.
- Reveal ceremony centred and symmetric; token drops + ring, cards flip (mid-flip shot), `prefers-reduced-motion` off.
- 1366x768 cannot fit the home screen (secret cards with lore are ~250 px each): the window scrolls and Ready
  stays in view as a sticky bar; its full-width band appears only while stuck (`@container scroll-state`,
  Chrome 133+; older browsers show the button without the band). Hacan/Sol fit at 1920x1080; Winnu at 1920
  scrolls 64 px; reveal at 1366 scrolls ~12 px with Begin visible.
- Winnu: the 6 tech options are a 2-column grid scrolling inside `max(260px, 42vh)` with a fade edge,
  instead of a 2400 px column (hook via `.techChooser > * > :last-child`, StartingTechChoice untouched).

Shots (scratch Playwright script driving the solo flow on :8100/:5273; `before/` = state before this ticket):
- `fuzz_reports/setup/after/`: sol_home_1366x768, sol_home_1920x1080, sol_problem_1366x768,
  hacan_home_1366x768, hacan_home_1920x1080, hacan_picked_1366x768, hacan_picked_1920x1080,
  hacan_problem_1366x768, winnu_home_1366x768, winnu_home_1920x1080, winnu_picked_1366x768,
  winnu_picked_1920x1080, winnu_problem_1366x768, reveal_1366x768, reveal_1920x1080, reveal_mid_1920x1080 (.png)
- `fuzz_reports/setup/before/`: sol_home, hacan_home, hacan_picked, winnu_home, winnu_picked, reveal
  (each 1366x768 + 1920x1080), reveal_mid_1920x1080 (.png)

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/domains/setup` clean;
`npx vitest --run src/domains/setup src/styles` 29 files / 303 tests passed (includes `minFontSize`).
Skipped: `npm run build` (no import/asset/Vite change), e2e suite, backend QA (frontend-only).

For the orchestrator to decide:
- The Custodians token lands on its own (no Mecatol Rex art in the window); say if a Mecatol tile under it is wanted.
- In 1-planet homes the planet strip sits centred in a tall column (the secret column sets the height); accepted
  as the price of a shared baseline.

### Attempt 2

Reviewer SHOULD_FIX:
- Reveal for variant-only objectives (PAX `bsp_*`): `RevealedObjective` keeps `ObjectiveDetailsCard` when
  the key is in the static data, and otherwise uses `VariantStageOneCard` (`GameSetupOverlay.tsx`). That card
  has the same DetailsCard frame, title, Requirement section and lore, filled from the variant-aware
  `getPublicObjective`, so name, text and VP always show. New test "reveal shows a variant-only Stage I
  objective (PAX bsp_*)" uses `setVariantData` with `bsp_test_reveal` and checks name, text, "1 VP" x2 and
  "Stage I objective" x2 inside the "Stage I objectives" region.

Reviewer NITs, all fixed:
- `styles.revealFlip` removed.
- Unused `--n` removed.
- `.revealFront` is declared once.
- Reduced motion also sets `.choice { transition: none }`.

Opus shot check:
1. No sticky bar any more. The footer slot is in the flow and never covers content. On screens up to 860 px
   tall: the secret cards drop their story text (it is clamped to 3 lines above that), the header and
   panel padding are tighter, and Reset moved into the "Your home" heading row. Measured overflow at
   1366x768: 0 px for Sol and Hacan, and also 0 px for Winnu and the reveal.
2. 1-planet home: the strip is drawn larger (`zoom` 1.45; 1.8 on screens 900 px or taller) and centred
   with its ships. "In space" is now a row of unit icon chips (`Unit` sprite + name, `aria-label="Ships in
   space"`) for every home, not a text line.
3. Hacan: planets start right under the heading, with the ship chips below them. The problems slot is the
   only thing on the bottom line.
4. Winnu: the tech cards sit in their own scroll box (`techScroll`; `clamp(200px, 27vh, 340px)`, 160 px
   on short screens) with the ds `MoreBelowAnchor` "More below" cue. The "Choose 1 starting technology"
   line is fully visible. When the tech chooser is shown, the single planet strip stays at normal size.

(f) re-checked by measured rects + eye:
- Home and secret columns share top and bottom in every shot.
- Removing or adding infantry and picking a secret moves nothing by 1 px.
- Ready is always below the columns: Sol 1366 at 627..669; Hacan 1920 at 867..909.
- Window overflow is 0 px in all 8 home and reveal views, both sizes.

Shots in `fuzz_reports/setup/after2/`, all `.png`:
- sol_home_1366x768, sol_home_1920x1080, sol_problem_1366x768
- hacan_home_1366x768, hacan_home_1920x1080, hacan_picked_1366x768, hacan_picked_1920x1080,
  hacan_problem_1366x768
- winnu_home_1366x768, winnu_home_1920x1080, winnu_picked_1366x768, winnu_picked_1920x1080,
  winnu_problem_1366x768
- reveal_1366x768, reveal_1920x1080, reveal_mid_1920x1080

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/domains/setup` clean;
`npx vitest --run src/domains/setup src/styles` 29 files / 304 tests passed. Skipped: `npm run build`, e2e, backend.

Left for the orchestrator:
- Hacan at 1920 keeps about 130 px of free space at the bottom of the home column, because the secret
  column sets the height.
- At 1366x768 Winnu's tech box shows about one row plus the cue. That is the price of fitting without
  a scroll.

Opus shot check (attempt 2): OK (fuzz_reports/setup/after2/{sol,hacan,winnu}_home_{1366x768,1920x1080}.png, reveal_*). Attempt 1 findings (sticky Ready band over secret text at 1366, empty 1-planet box, dead space under the heading, Winnu tech grid cut without cue) fixed. Residual, not blocking: Winnu 1366 'More below' cue sits over the first tech card's text; ~130 px empty under the ship chips in the home column at 1920 (Hacan, Sol) because the secret column sets the height.
