---
id: T-0674
title: Lore and quote text go back to the old readable serif (Georgia stack) instead of Ambroise Firmin
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

Quotes and lore (main menu transmission quote, Chronicle, faction lore, intro, victory texts) read in the old
serif again. The Ambroise Firmin face that T-0670 put on them is hard to read (user report 2026-12-17: "ten nowy
font do lore i cytatów nieczytelny, wróćmy ten stary").

## Context

- T-0670 (`a385503f`) added `--ds-font-serif: "Ambroise Firmin", Georgia, serif;` in `frontend/src/ds/tokens.css`
  and pointed every lore/quote `font-family` at it. Before T-0670 most of those places used
  `Georgia, "Palatino Linotype", "Book Antiqua", serif` (some `Georgia, "Times New Roman", serif`), a few
  `"Ambroise Firmin", ...`.
- `frontend/src/domains/setup/GlyphText.module.css` used `"Lazaxian", Georgia, serif` before T-0670 (the
  Lazaxian script effect); T-0670 replaced it with the serif token and left stale comments.
- The token system and `frontend/src/styles/tokenDiscipline.test.ts` stay: change the token value, do not
  reintroduce literal font stacks in modules.

## Steps

1. `--ds-font-serif` becomes `Georgia, "Palatino Linotype", "Book Antiqua", serif` (no Ambroise Firmin).
2. GlyphText gets its Lazaxian face back through a token (e.g. `--ds-font-glyph: "Lazaxian", var(--ds-font-serif)`
   in `ds/tokens.css`), so `tokenDiscipline.test.ts` stays green; fix its stale comments.
3. `frontend/src/ds/STYLE.md` and `docs/UI_DECISIONS.md` (the one T-0670 line): quotes/lore use the Georgia
   serif stack; Ambroise Firmin is no longer used for body quotes (user decision 2026-12-17).
4. Grep `Ambroise` in `frontend/src`: any remaining use outside font definitions is listed in `## Result`
   (do not change brand/boot faces).

## Done when

- No lore/quote text resolves to Ambroise Firmin; the menu quote, Chronicle and faction lore render in Georgia.
- GlyphText renders Lazaxian again.
- `tokenDiscipline.test.ts`, DS and styles tests green; build passes.

### Anti-vacuity

- A test (extend `tokenDiscipline.test.ts` or `ds` tests) asserts `--ds-font-serif` does not contain
  `Ambroise`; it fails on the T-0670 value.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/styles src/domains/setup
npx vitest --run src/ds src/styles src/pages src/domains/setup src/domains/chronicle
npm run build
```

## Out of scope

- Titles (Slider stays), the gold, sizes, layout; brand wordmark and boot studio cards.

## Result

Changed files:
- `frontend/src/ds/tokens.css` — `--ds-font-serif: Georgia, "Palatino Linotype", "Book Antiqua", serif;`; new `--ds-font-glyph: "Lazaxian", var(--ds-font-serif);`.
- `frontend/src/domains/setup/GlyphText.module.css` — `.glyph` and `.front` use `var(--ds-font-glyph)`, `.plain` uses `var(--ds-font-serif)`; stale comments rewritten (English) to name the tokens.
- `frontend/src/domains/setup/GlyphText.tsx` — header comment only (names `--ds-font-glyph`).
- `frontend/src/ds/STYLE.md` — "One font per role": Georgia serif for quotes/lore, Lazaxian glyph token, Ambroise Firmin = brand wordmark only.
- `docs/UI_DECISIONS.md` — line 5 single-sources line updated (Georgia serif quotes/lore, Lazaxian glyph token, Ambroise brand-only, user decision 2026-12-17).
- `frontend/src/styles/tokenDiscipline.test.ts` — two new tests: `(e) lore serif is the readable Georgia stack, not Ambroise Firmin (T-0674)` and `(e) GlyphText uses the glyph token for the script and the serif token for the translation (T-0674)`.

`Ambroise` grep in `frontend/src` (Step 4):
- Brand/boot faces (kept, out of scope): `styles/fonts.css` (`@font-face`), `shared/ui/Logo.module.css` (`font-family: "Ambroise Firmin", var(--ds-font-display), serif`), `pages/home/BootOpening.module.css` (`--serif`), `pages/home/BootOpening.tsx` (preload list).
- Comments only (no rule uses it): `pages/StartScreen.module.css:225`, `shared/ui/Logo.tsx:6`, `shared/ui/Logo.module.css:3`, `domains/victory/VictoryScreen.module.css:3`, `domains/setup/GameIntro.tsx:378`, `domains/setup/FactionBackdrop.tsx:428,482`, `domains/setup/FactionBackdrop.module.css:6`, `domains/player/components/PlayerTab/board/FactionSheet.module.css:100`, `ds/tokens.css` (new comment), `ds/STYLE.md`, `styles/tokenDiscipline.test.ts` (new test names). The stale comments outside this ticket's scope were left alone.

QA (run in `frontend/`, this session):
- `npx tsc --noEmit -p tsconfig.app.json` — pass (No errors found).
- `npx eslint src/ds src/styles src/domains/setup` — pass (No issues found).
- `npx vitest --run src/ds src/styles src/pages src/domains/setup src/domains/chronicle` — 58 files / 585 tests passed.
- `npm run build` — pass (built in 2m50s).

Skipped: no e2e (per ticket); no backend QA (frontend-only change).

### Anti-vacuity
- Test: `token discipline (T-0670) > (e) lore serif is the readable Georgia stack, not Ambroise Firmin (T-0674)`.
  - Reverted `--ds-font-serif` to the T-0670 value `"Ambroise Firmin", Georgia, serif;` → FAIL at `tokenDiscipline.test.ts:177` `expect(serif).not.toMatch(/ambroise/i)` → `expected '"Ambroise Firmin", Georgia, serif' not to match /ambroise/i`.
- Test: `token discipline (T-0670) > (e) GlyphText uses the glyph token for the script and the serif token for the translation (T-0674)`.
  - Reverted `.glyph` to `var(--ds-font-serif)` → FAIL at `tokenDiscipline.test.ts:187` `expect(family("glyph")).toBe("var(--ds-font-glyph)")` → `expected 'var(--ds-font-serif)' to be 'var(--ds-font-glyph)'`.
- Restored both hunks → both tests green (`7 passed`).

Open questions: none.
