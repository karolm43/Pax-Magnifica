---
id: T-0337
title: Tidy the Reactions panel: grouped sections, explained durations, canonical labels
status: done
owner: designer
scope: frontend
created: 2026-12-11
---

## Goal

The existing Reactions popover reads as one organised settings panel: controls grouped under
plain headings, every duration and toggle explained in one line, labels identical wherever the
same setting appears, and the already-backed muted components and AFK state visible — without
adding any new setting or changing any behaviour.

## Context

- User decision 2026-12-11: tidy and nicely describe the whole existing Reactions panel; do not
  build a new panel or new controls. Presentation only — zero backend/state changes needed (all
  fields already projected: `src/api/web_game.py:262-301`).
- Panel: `ReactionSettings` in
  `frontend/src/domains/game-shell/components/TurnControls/ReactionSettings.tsx` (trigger
  `:135-148`, rows `:170-203`, switches `:205-221`, combat hits `:224-238`, CooperativeSettings
  `:240-242`, "Never asked about" chips `:244-276`, notes `:278-287`), mounted in
  `TurnControls.tsx:481-486`; styles in `ReactionSettings.module.css`. Labels are English today —
  keep the UI language.
- Disorder found by audit (2026-12-11):
  - Duration options (`durations()` `:71-83`) are bare labels; nothing says when a pass lapses.
  - Ordering mixes scopes: permanent declarations, the next-declaration-only "unless something
    changes" toggle (`:205-211`), permanent only-involved, per-combat hits, per-turn agents.
  - `mutedComponents` is projected (`web_game.py:292-296`) and used by the in-banner quick pass,
    but never shown in "Never asked about", so it cannot be undone from the panel; the `afk`
    field is projected (`web_game.py:290`) and typed but never rendered.
  - The trigger summary prints raw duration values (`reactionSummary` `:88-95`, e.g.
    "Passing: this combat") instead of the row labels.
  - "Never asked about" chips (`:244-276`) have no explanatory note and no scope.
- Tests: `ReactionSettings.test.tsx` queries by role/label (segmented groups, switches, dialog);
  keep those accessible names stable except where this ticket deliberately unifies a label.
  Frontend conventions (AGENTS.md): tests query by ARIA roles; reuse ds components
  (`SegmentedControl`, `Switch`, `Popover`, `NumberInput`).
- Label alignment for the in-banner shortcut is NOT here: `ReactionQuickPass` wording is aligned
  to this panel's canonical label in T-0334 (same folder as the banner, disjoint from this
  ticket's TurnControls files).

## Steps

1. `ReactionSettings.tsx` + `ReactionSettings.module.css` — group the popover into headed
   sections (Pass in advance / When to ask me / Combat / Agents & abilities / Never asked about /
   How it works), moving per-combat controls under Combat; keep every existing control, field
   and handler.
2. Same files — explain durations: one short line under the Pass in advance heading (or per-row
   note) stating that durations lapse at the named moment (turn/agenda/combat/round end, Always =
   until changed here), reusing the existing English copy style of the row descriptions.
3. Same files — render the two already-backed-but-hidden states read-only where they belong:
   `mutedComponents` chips inside "Never asked about" (removal through the same endpoint the
   in-banner quick pass already uses to toggle component mutes; if no such endpoint exists, stop
   and report — backend is out of scope), and an AFK line showing strikes when `afk` > 0.
   Add the missing one-line explanation above the chips.
4. Same files — humanise `reactionSummary`: duration words match the row labels; capitalised.
5. `ReactionSettings.test.tsx` — extend role-based cases: section headings present, duration
   explanation visible, muted-component chip rendered and removable, AFK line shown when strikes
   > 0 and hidden at 0, summary label humanised. Existing cases keep passing.

## Done when

- Opening Reactions shows headed sections; every duration/toggle has a one-line explanation.
- Muted components appear under "Never asked about" and can be re-asked about from the panel (or
  the ticket reports the missing endpoint instead of adding backend).
- The AFK strike count is visible when > 0; the trigger summary uses the same words as the rows.
- Test: step-5 cases pass; no backend file touched (`git diff --stat` shows frontend only).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/game-shell/components/TurnControls
```

## Out of scope

- Any new setting, field or endpoint; backend (`src/core`, `src/api`) and prefs semantics.
- The reaction banner/waiting surface and quick-pass label alignment (T-0334).
- New components or a redesign of the popover shell; layout within the popover only.

## Result

Executed by builder (Muse Ember) in place of designer (unavailable, user decision 2026-12-11). Presentation only.

### Changed files

- `frontend/src/domains/game-shell/components/TurnControls/ReactionSettings.tsx`
- `frontend/src/domains/game-shell/components/TurnControls/ReactionSettings.test.tsx`
- `ReactionSettings.module.css` and `CooperativeSettings.tsx` unchanged (existing `.section`/`.title`/`.note`/`.chips` styles reused as-is; Agents & abilities already was a headed section).

### Sections / copy added

- Grouped into headed sections (existing `styles.section` + `styles.title`): Pass in advance (incl. the "…unless something changes" switch), When to ask me (only-involved switch + AFK line), Combat (combat-hits row moved under its heading), Agents & abilities (existing `CooperativeSettings`, untouched), Never asked about, How it works (window-timing + Quick windows note moved here).
- Duration explanation under Pass in advance: "A pass lapses at the moment you picked: “This combat” ends with the combat, a wider pass ends with the turn, agenda or round, and “Always” lasts until you turn it off here."
- "Never asked about" now always renders with a one-line explanation ("Cards, offers and components you told us not to ask about - use “Never ask” … Click a chip to be asked again."); the "Use Never ask…" sentence moved here from the bottom note (no duplication).

### Muted components / endpoint

- Rendered as chips in "Never asked about": name from `prefs.windowComponents` when present, else the existing `resolveEffectName(key)` helper; visible text appends the duration label (e.g. "· This round").
- Removal uses the same endpoint the in-banner `ReactionQuickPass` already uses — `postReactionPrefs` with `{ mute_components: { [key]: null } }` (null = undo; backend `reaction_prefs.py` already supports it). No backend added or touched.

### AFK line

- `prefs.afk` is projected as a boolean (`web_game.py:290` → `is_afk`, true at ≥2 strikes); no strike count is projected, so no count can be shown without backend (out of scope). Line shown when `afk === true`, under "When to ask me": "AFK: you have not answered the last reaction windows, so the game passes for you until you act." Hidden at false/undefined. Flagging the ticket's "strikes > 0 / strike count" wording: only boolean presence is available in the projection.

### Humanised summary + label unification

- `reactionSummary` now uses the row duration labels, capitalised: "Passing: This round / This turn / This combat / This agenda" (was raw "Passing: this round"). Deliberate unification #1 (summary ↔ row labels, via one `DURATION_LABELS` map identical to `durations()` labels); "Auto-pass" and "Only mine" unchanged. No other accessible names changed; trigger aria-label follows the summary as before. Existing test expectation updated accordingly.

### Tests

- Extended `ReactionSettings.test.tsx`: section headings + duration/chips explanations present; muted-component chip rendered with its span and removable via `mute_components: { key: null }`; AFK line shown at `afk: true` and hidden at false; summary cases for turn/combat/agenda labels. All role/label queries.

### Anti-vacuity

- Temporarily disabled the production changes (raw summary, renamed heading, AFK block forced off, muted-components emptied): `ReactionSettings.test.tsx` — 4 failed / 7 passed, incl. `expected 'Passing: this round' to be 'Passing: This round'` and `Unable to find role="button" and name "Ask again about Chosen Component"`. Restored; green again (below).

### QA

- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/domains/game-shell/components/TurnControls` — clean.
- `npx vitest --run src/domains/game-shell/components/TurnControls` — 6 files, 27 tests passed (ReactionSettings.test.tsx 11 tests). Pre-existing React `act(...)` stderr warnings unchanged.
- `git diff --stat` for this ticket: only the two frontend files above (+ this ticket); no backend file touched by this work (other dirty files in the tree belong to parallel lanes).

### Style / i18n notes

- No new components, CSS classes, colors, fonts or sizes (CSS file untouched); reused ds `Popover`/`SegmentedControl`/`Switch` and existing module styles. English UI copy kept, in the existing row-description style. No new settings, fields, handlers or prefs semantics changed.
