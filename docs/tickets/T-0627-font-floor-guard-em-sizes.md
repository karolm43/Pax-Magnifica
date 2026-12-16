---
id: T-0627
title: 12 px floor guard catches em sizes that fall under 12 px; Faction backdrop paywall notice fixed
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

No UI text renders under 12 px. The guard currently treats `em` like `rem` (0.75 = 12 px), so a `0.88em` inside a
12 px parent (10.6 px) passes unnoticed - the Faction backdrop paywall notice does exactly that.

## Context

- Guard `frontend/src/styles/minFontSize.test.ts:12-14` (`MIN_EM = 0.75`), `underFloor` `:19-24`, regex `:66`,
  checks `:72-111`; `maskFlooredMax` `:27-48` ignores `max(var(--text-...), ...)` spans; self-test `:161`.
- Offender: `frontend/src/domains/setup/FactionBackdrop.module.css:808-811` `.paywallNotice { font-size: 0.88em }`;
  its parent `article.lore` is fitted by JS down to 12 px (`FactionBackdrop.tsx:456-476`). `.unlockBtn` `:816,823`
  already uses `max(var(--text-data), 0.76em)` (correct pattern; `--text-data: 0.75rem`, `typography.css:39`).
- Rule for the guard (director decision): a bare `em` font size below `1` is an offender, because the parent may
  already sit at the 12 px floor; the allowed form is `max(var(--text-...), <n>em)`. `em >= 1` stays allowed.

## Steps

1. `frontend/src/styles/minFontSize.test.ts` - `em` values `< 1` are offenders unless masked by `maskFlooredMax`;
   extend the self-test with `0.88em` (offender) and `max(var(--text-data), 0.88em)` (allowed).
2. Run it and list every new offender in `## Result`. If there are more than 12 offending files, stop, set
   `status: blocked` and write `## Question` with the list (the director re-splits).
3. Fix each offender with the `max(var(--text-...), <n>em)` form (styles only), starting with `.paywallNotice`.

## Done when

- Guard fails on a bare `0.88em`, passes on the floored form; whole `src/styles` suite green.

## QA

```bash
cd frontend
npx vitest --run src/styles
npx eslint src/styles
```

## Out of scope

- Any `.tsx` logic; layout changes beyond the font-size declarations.

## Result

Changed files:
- `frontend/src/styles/minFontSize.test.ts` â€” `MIN_EM = 1` (bare `em < 1` is an offender unless floored by `max(var(--text-...), ...)`); self-test adds `font-size: 0.88em;` (offender), `max(var(--text-data), 0.88em)` (allowed), `1em` (allowed).
- `frontend/src/domains/setup/FactionBackdrop.module.css` â€” `.paywallNotice` `0.88em` â†’ `max(var(--text-data), 0.88em)`.
- `frontend/src/domains/setup/GameIntro.module.css` â€” `.author` `0.9em` â†’ `max(var(--text-data), 0.9em)`; `.outroLine` `0.95em` â†’ `max(var(--text-data), 0.95em)`.
- `frontend/src/domains/victory/VictoryScreen.module.css` â€” `.author` `0.9em` â†’ `max(var(--text-data), 0.9em)`; `.outroLine` `0.95em` â†’ `max(var(--text-data), 0.95em)`.

Offenders reported by the widened guard (5 lines in 3 files, under the 12-file limit):
- `domains/setup/FactionBackdrop.module.css:811` font-size 0.88em
- `domains/setup/GameIntro.module.css:208` font-size 0.9em
- `domains/setup/GameIntro.module.css:248` font-size 0.95em
- `domains/victory/VictoryScreen.module.css:578` font-size 0.9em
- `domains/victory/VictoryScreen.module.css:608` font-size 0.95em

QA (frontend/):
- `npx vitest --run src/styles` â€” 3 files, 16 tests passed.
- `npx eslint src/styles` â€” no issues.
- `npx vitest --run src/domains/setup src/domains/victory` â€” 28 files, 293 tests passed.
- `npx eslint` on the three changed `.module.css` â€” ignored by config (0 errors, 3 "no matching configuration" warnings). No frontend `tsc` needed (no TS/TSX changed); no backend QA (frontend-only).

### Anti-vacuity
- Guard rule: with `MIN_EM = 0.75` temporarily restored, `npx vitest --run src/styles/minFontSize.test.ts` failed at `minFontSize.test.ts:166` â€” `font-size: 0.88em;: expected [] to not deeply equal []` (selftest). Restored `MIN_EM = 1`.
- CSS fix: with `.paywallNotice` temporarily reverted to `font-size: 0.88em;` under the new guard, the test failed at `minFontSize.test.ts:150` â€” `"\\domains\\setup\\FactionBackdrop.module.css:811 font-size 0.88em"`. Restored `max(var(--text-data), 0.88em)`; suite green again.

Open questions: none.
