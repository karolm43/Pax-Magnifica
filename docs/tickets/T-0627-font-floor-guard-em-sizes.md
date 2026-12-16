---
id: T-0627
title: 12 px floor guard catches em sizes that fall under 12 px; Faction backdrop paywall notice fixed
status: open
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
