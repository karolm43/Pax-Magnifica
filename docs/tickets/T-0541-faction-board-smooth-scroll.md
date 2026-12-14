---
id: T-0541
title: Lobby faction board scrolls smoothly - no jumping headers, tiles or late images
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Progress

- Done: read ticket + `FactionBoard.tsx:204-280`, `FactionBoard.module.css` (full), `FactionThumb.tsx`, `FactionThumb.test.tsx`, `SeatRow.tsx`/`.module.css` portrait usage, `portraitCandidates` in `../FactionBackdrop.tsx:35-46`. Graph query run (noisy, files confirmed directly).
- Findings (causes, static audit — no live scroll capture run):
  1. Sticky headers cannot be made stable in CSS alone: `FactionBoard.tsx:213-279` renders every `h3.sectionHeader` + grid as fragments directly in the one scroller (no per-group wrapper), so each header's sticky containing block is the whole scroller — headers pile at `top:0` and the next abruptly
     covers the previous (pop). Worse, `FactionBoard.module.css:132-133` uses a translucent `color-mix(...92%, transparent)` background + `backdrop-filter: blur(8px)`: the browser must re-blur the backdrop behind every stuck header on every scroll frame = paint jank. Ticket step 2 allows non-sticky when stability is impossible -> make headers static, opaque, fixed-height, no blur.
  2. Hover lift `FactionBoard.module.css:169-173` (`translateY(-3px)`) fires on tiles passing under a still cursor while scrolling; every tile visibly jumps 3px up as it enters the cursor. Fix: gate under `@media (hover:hover) and (pointer:fine)`, drop the transform (keep border/glow), drop `transform` from the tile transition.
  3. Scrollbar reflow: `.tiles:117-123` has no `scrollbar-gutter` -> grid `auto-fill minmax(clamp(150px,11vw,210px),1fr)` (`:143`) reflows if the scrollbar toggles. Fix: `scrollbar-gutter: stable`.
  4. Late portraits `FactionThumb.tsx:40-46`: no `width`/`height`, no `decoding`, no load fade; `onError` candidate swaps pop. Portraits measure ~1704x2304 / 1792x2400 (3.0-3.5 MB PNGs in `frontend/public/faction_portraits/`) -> use 600x800 (3:4) ratio hint, `decoding="async"`, `data-loaded` per-src flag, fade via `.cardPortrait` CSS in `FactionBoard.module.css`. Box already fixed (`.cardArt` flex:1 + absolute inset-0 img), so fallback swaps keep the same box; attrs are the pre-load ratio hint + testable contract. SeatRow plate (`platePortrait`, absolute inset-0 in a 36px box) is unaffected visually by width/height attrs (CSS wins) and ignores `data-loaded` (no opacity rule there).
- Done: `FactionThumb.tsx` — `width=600 height=800`, `decoding="async"`, per-src `data-loaded` (`loadedSrc` state reset on faction change; `onLoad` gated on `naturalWidth>0`; ref covers already-cached completes). `FactionBoard.module.css` — `.tiles{scrollbar-gutter:stable}`; `.sectionHeader` static/opaque `var(--ds-ground)`/fixed `min-height:32px`, no `backdrop-filter`, no sticky/z-index; `.tile` transition drops `transform`; hover moved under `@media (hover:hover) and (pointer:fine)` as paint-only border+shadow glow (no translate); `.cardPortrait{opacity:0}` + `[data-loaded="true"]{opacity:1}` fade, disabled under reduced-motion; draw-two header centred with `justify-content:center` (now flex). Test extended: sizing/`decoding`/lazy, `data-loaded` absent->present on load, cleared on error-candidate swap.
- Done: QA run (see `## Result`); status -> review.
- Not touched (parallel builder): `SettingsColumn.tsx`, `LobbyRoom.tsx`, `LobbyRoom.test.tsx`, `setup/creator/**`, `useSetupStore.ts`, and `FactionBoard.tsx` itself (no section wrapper — see finding 1).
- Attempt 2 (reviewer CHANGES_REQUESTED): fix the cached-broken gap in the ref guard (`complete && naturalWidth===0` must advance the ladder, bounded at the last candidate), stabilise the ref callback via `useCallback` keyed on src, add the broken-candidate test (prototype-mocked `complete`/`naturalWidth`), add the `querySelector` rationale comment (decorative `alt=""` => no ARIA img role), and run the anti-vacuity check (new tests vs pre-fix `FactionThumb.tsx` must fail, then restore + green). jsdom check: an `img` with src starts `complete=false`, so the broken branch will not fire spuriously in the existing tests.
- Attempt 2 done: `FactionThumb.tsx` — shared bounded `advanceCandidate` (ref broken-complete + `onError`), stable per-src `useCallback` ref, and the `[faction.id]` reset skips its mount run (the new test proved the mount run batched with and undid the ref advance). Anti-vacuity: pre-fix component -> 3 new tests fail / 3 old pass; restored -> 6/6. QA in `## Result` -> `### Attempt 2`; status stays review.
- Attempt 3 (reviewer CHANGES_REQUESTED): broken-candidate advance is not idempotent under StrictMode's simulated ref remount (ref(node)->ref(null)->ref(node) runs `advanceCandidate()` twice, skipping the second candidate). Fix: advance only when `candidates[index] === failedSrc` (per-src idempotent, still bounded). New StrictMode test: src-keyed prototype mock (1st candidate broken-complete, 2nd good-complete) must end on the 2nd candidate marked loaded; also wrap the existing load/reset tests in StrictMode. Anti-vacuity vs the attempt-2 file (saved aside, restored for the failing run, then the fix re-applied).
- Attempt 3 done: per-src idempotent `advanceCandidate(failedSrc)` in `FactionThumb.tsx`; StrictMode broken-first/good-second test + StrictMode wraps on the load/reset tests. Anti-vacuity: attempt-2 code -> only the new test fails (`sol.jpg` skipped, landed on `sol.jpeg`); fixed code -> 7/7. QA in `## Result` -> `### Attempt 3` (tsc exit 0, eslint clean, room 78 passed); status stays review.

## Result

Files changed (only the in-scope ones):

- `frontend/src/domains/setup/room/FactionBoard.module.css` — `.tiles` gains `scrollbar-gutter: stable`; `.sectionHeader` is now static, opaque (`var(--ds-ground)`), fixed `min-height: 32px`, no sticky/z-index/`backdrop-filter`; `.tile` transition no longer includes `transform`; `:hover` moved under `@media (hover:hover) and (pointer:fine)` and is paint-only (border + shadow glow, no `translateY`); `.cardPortrait` fades in (`opacity: 0` -> `[data-loaded="true"] { opacity: 1 }`, transition dropped under reduced-motion); draw-two header centred via `justify-content: center`.
- `frontend/src/domains/setup/room/FactionThumb.tsx` — portrait `<img>` now has `width={600} height={800}` (3:4, measured from the ~1704x2304 / 1792x2400 source portraits), `decoding="async"`, and a per-src `data-loaded` flag (`loadedSrc` reset on faction change, set in `onLoad` when `naturalWidth > 0`, plus a ref guard for already-cached completes; an error-candidate swap clears it because the new src differs).
- `frontend/src/domains/setup/room/FactionThumb.test.tsx` — two new tests: explicit 600x800 + `decoding="async"` + `loading="lazy"` and `data-loaded` absent->present on load; flag cleared (and size/decode retained) after an error swaps candidate.

What caused the jank (static audit of the three suspects from the ticket, all confirmed in code):

1. Sticky headers popped and cost paint per frame. `FactionBoard.tsx:213-279` renders each `h3.sectionHeader` as a fragment child of the single `.tiles` scroller with no per-group wrapper, so every header's sticky containing block is the whole scroller: stuck headers pile at `top: 0` and the next group's header abruptly covers the previous one. The header was also translucent (`color-mix(... 92%, transparent)`) with `backdrop-filter: blur(8px)`, forcing the browser to re-blur the tiles behind every stuck header on every scroll frame. Because a stable sticky needs a wrapper element in `FactionBoard.tsx` (out of scope here), the ticket's allowed fallback was taken: non-sticky, opaque, fixed-height headers with zero per-frame backdrop work. **Orchestrator decision requested:** if sticky group headers are wanted back, that needs a follow-up ticket touching `FactionBoard.tsx` to wrap each group in its own element (then `position: sticky` works correctly); the opaque/no-blur part should stay either way.
2. Hover lift fired while scrolling: `.tile:hover { transform: translateY(-3px) }` triggered on every tile passing under a still cursor, so the tile under the pointer visibly jumped 3px as the list moved (plus a transform transition to composite each time). Now hover is a border/shadow glow only, gated to `(hover: hover) and (pointer: fine)`, and `transform` is out of the tile transition.
3. Late images popped and reflowed columns: portraits are 3.0-3.5 MB PNGs at ~1700x2300 loaded `lazy` with no size attributes, no async decoding and no fade — each tile popped in at full opacity mid-scroll (and error-fallback swaps popped again), while the scroller had no `scrollbar-gutter`, so the `auto-fill minmax(clamp(150px,11vw,210px),1fr)` grid could reflow when the scrollbar appeared. Now the box is reserved (600x800 ratio hint + fixed `.cardArt` area, same box across fallbacks), decoding is async, images fade in from the tile background, and the gutter is stable from first paint.

How it was measured/verified: no live-browser scroll capture was run (needs the running shell); verification is code-level + tests. (a) The three mechanisms above are directly visible in the pre-fix CSS/TSX (sticky-with-fragment-parent, backdrop blur, hover translate under a still cursor, no gutter/sizes). (b) New vitest cases pin the `FactionThumb` contract (sizes, `decoding`, loaded-flag lifecycle incl. fallback swap). (c) `npx vitest --run src/domains/setup/room` green (below) proves the board/seat consumers still render and behave. The remaining proof is the orchestrator's screenshot/scroll check.

Exact screen state to screenshot (Opus screenshot check before done):

1. Lobby room (host), `FactionBoard` centre tab, expansion filter = All, no search query, viewport 1366x768 and again 1920x1080: scroll the faction list slowly from the first group to a later group with the mouse cursor held still over the tiles — headers must scroll away with their groups (no stuck/overlapping header at the top), tiles under the cursor must not jump 3px, columns must not reflow, portraits fade in inside their tiles (tile background before load).
2. Same state with the cursor hovering one tile (no scrolling): border+shadow glow only, tile does not move.
3. Draw-two live state (dealt pair): header centred, tiles large/centred as before.

QA (run in `frontend/`):

- `npx eslint src/domains/setup/room` — clean (exit 0, no output).
- `npx vitest --run src/domains/setup/room` — 6 files, 78 tests passed (pre-existing React `act(...)` warnings from `LobbyRoom.test.tsx`/Popover, unrelated).
- `npx tsc --noEmit -p tsconfig.app.json` — exit 2, but the only errors are in `src/pages/home/Transmission.test.tsx:10,82` (`PORTRAIT_FRAMING`/`framedElement` unused) — that file is another builder's in-progress work in this shared tree (`git status` shows it modified alongside `MainMenu.*`, `portraitFraming.*`), not touched here; zero errors in `src/domains/setup/room/**`. Re-run tsc once that work lands.
- `npm run build` skipped: no imports, assets or Vite config changed (CSS/TSX edits inside existing files only).

Skipped checks: live scroll/perf capture at 1366x768 and 1920x1080 (orchestrator screenshot check, states above); backend QA (frontend-only). Nothing committed.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (same scope; `FactionBoard.module.css` unchanged this attempt):

- SHOULD_FIX 1 (broken cached candidate): `FactionThumb.tsx` ref guard now handles `complete && naturalWidth === 0` by advancing the ladder exactly like `onError`, via a shared bounded `advanceCandidate` (`Math.min(i+1, candidates.length-1)`, also used by `onError` now) — a candidate that completed broken before handlers were wired no longer leaves the board tile at `opacity: 0` forever. New test mocks `complete`/`naturalWidth` on `HTMLImageElement.prototype` (restored in `finally`): with every candidate broken-complete the walk stops at the last candidate, `src` is the last candidate (not the first), and `data-loaded` stays absent.
- Bug the new test caught in the attempt-1 code: the `[faction.id]` reset effect also ran on mount, batching with (and undoing) the ref guard's advance/load-mark. It now skips its first run (`prevFactionIdRef` seeded with the initial id) and only resets on a real faction change.
- NITs: the ref is now a stable `useCallback` keyed on `[src, advanceCandidate]` (no setState on every re-render for already-loaded tiles); `FactionThumb.test.tsx` carries the one-line rationale for `container.querySelector` (decorative `alt=""` has no ARIA img role).

### Anti-vacuity

Ran the new `FactionThumb` tests against the pre-fix component (`git stash push -- frontend/src/domains/setup/room/FactionThumb.tsx` only, test file kept), then `git stash pop`:

- Pre-fix (HEAD `FactionThumb.tsx`): `npx vitest --run src/domains/setup/room/FactionThumb.test.tsx` -> **3 failed, 3 passed** (exit 1). The 3 new tests failed: sizing/decoding assertions (`decoding` expected `"async"`), `data-loaded` expected `true` after load (`false`), and broken-candidate walk expected last candidate `"/static/factions/sol.png"` but got `"/faction_portraits/sol.png"`. The 3 pre-existing tests passed.
- Restored (`git stash pop`): same command -> **6 passed** (exit 0). Full room suite below also green.

QA attempt 2 (in `frontend/`):

- `npx eslint src/domains/setup/room` — clean (exit 0).
- `npx vitest --run src/domains/setup/room` — 6 files, **77 tests passed** (attempt-1 count was 78; the parallel builder's `LobbyRoom.test.tsx` edits in this shared tree changed its count 35->33, and `FactionThumb.test.tsx` is 6/6).
- `npx tsc --noEmit -p tsconfig.app.json` — exit 2, but filtering the output for `domains/setup/room|FactionThumb|FactionBoard` is empty: no errors in scope. The errors are in the parallel builder's in-progress `frontend/src/domains/setup/creator/LobbyCreator.test.tsx` (untracked `creator/` dir in `git status`, not touched here). Re-run once that lands.
- Build skipped again (no imports/assets/Vite changes; `useCallback`/`useRef` are existing react imports extended in-place). Nothing committed.

### Attempt 3

Reviewer SHOULD_FIX addressed (`FactionThumb.tsx` + tests only this attempt):

- Idempotent advance: `advanceCandidate(failedSrc)` now steps only when the current candidate is still the failed one (`setIndex(i => candidates[i] === failedSrc ? i + 1 : i)`, still bounded at the last candidate), and both call sites pass the failing `src` (ref guard and `onError`). StrictMode's simulated ref remount (`ref(node) -> ref(null) -> ref(node)`) firing the guard twice for the same broken candidate is now a no-op on the second call instead of skipping the next candidate.
- New test: render inside `<React.StrictMode>` with a src-keyed prototype mock (first candidate broken-complete `naturalWidth 0`, the rest good-complete `600`) — asserts the img ends on the **second** candidate with `data-loaded="true"`. The existing load-flag and error-reset tests also render inside `<StrictMode>` now.

Anti-vacuity (vs the attempt-2 code, saved aside to a temp copy and restored for this run): with the attempt-2 `FactionThumb.tsx` back in place, `npx vitest --run src/domains/setup/room/FactionThumb.test.tsx` -> **1 failed, 6 passed**: only `does not skip the second candidate under StrictMode double-ref` failed (`expected '/faction_portraits/sol.jpeg' to be '/faction_portraits/sol.jpg'` — the double advance skipped the good second candidate, exactly the reviewed bug). With the attempt-3 fix restored: **7 passed**.

QA attempt 3 (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — **exit 0** (the parallel creator work that errored in attempt 2 has landed clean).
- `npx eslint src/domains/setup/room` — clean (exit 0).
- `npx vitest --run src/domains/setup/room` — 6 files, **78 tests passed** (counts in the shared tree move with the parallel builder's `LobbyRoom.test.tsx` edits; `FactionThumb.test.tsx` is 7/7).
- Build skipped (no imports/assets/Vite changes). Nothing committed; status stays review.

Opus shot check: OK (`fuzz_reports/shell/shots/lobby-room__1366.png`, `lobby-room__1920.png`; `npm run e2e:shell`
7 passed, 0 findings): opaque static group header, no overlap with the top bar, tiles and portraits inside fixed
boxes, unloaded tile shows its background only. Live scroll/hover motion not captured by stills.

## Goal

Scrolling the faction list in the lobby is smooth: group headers, tiles and portraits do not jump, pop or shift while
the list moves.

## Context

- User report 2026-12-14: "factions on the list jump while scrolling, it is not smooth".
- Board: `frontend/src/domains/setup/room/FactionBoard.tsx:204-280` (all groups rendered, no virtualisation), styles
  `frontend/src/domains/setup/room/FactionBoard.module.css`. Likely causes (explore, 2026-12-14):
  1. sticky group headers inside the scroller `:125-139` (`.sectionHeader { position: sticky; top: 0 }` in `.tiles`
     `:117-123`) popping as each group passes;
  2. hover lift `:169-173` (`.tile:hover { transform: translateY(-3px) }`) firing on tiles passing under a still cursor;
  3. lazy portraits with a fallback chain `frontend/src/domains/setup/room/FactionThumb.tsx:40-46` (`loading="lazy"`,
     `onError` -> next candidate, no size attributes) popping in late; grid columns
     `auto-fill minmax(clamp(150px,11vw,210px),1fr)` `:141-146` reflow when the scrollbar appears.
- Tiles have a fixed `aspect-ratio: 3/4` (`:153`) and absolutely positioned art (`:204-211`).

## Steps

1. Reproduce at 1366x768 and 1920x1080 (scroll the board in the shell audit or by hand) and confirm which causes apply.
2. `FactionBoard.module.css` - stable sticky headers (opaque background, fixed height, no layout change when stuck) or
   non-sticky if they cannot be made stable; hover lift only for `(hover: hover)` and without moving layout (e.g.
   outline / glow, or transform suppressed while scrolling); `scrollbar-gutter: stable` on the scroller.
3. `FactionThumb.tsx` - reserve the art box (width / height or the container size), `decoding="async"`, fade the image
   in on load instead of popping; fallback swaps keep the same box.
4. Add a vitest check that `FactionThumb` renders the image with explicit sizing and `decoding="async"`.

## Done when

- Scrolling the board shows no header pop, no tile jump, no column reflow; images fade in inside a fixed box.
- `npx vitest --run src/domains/setup/room` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup/room
npx vitest --run src/domains/setup/room
```

## Out of scope

- Board behaviour (filters, picking), the Milty tabs (T-0536), the preview window (T-0540).
