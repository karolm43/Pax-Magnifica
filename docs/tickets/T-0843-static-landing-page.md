---
id: T-0843
title: Static landing page on free hosting - title, trailer slot, "Play" button, play hours
status: open
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

A public page that stays up even when the user's PC is off: the game's name and mood, a place for the trailer, a
"Play" button that goes to the game's address, and the hours the game is usually online. It is the link the user
shares first.

## Context

- Plan: `docs/plans/online-beta.md` (Solution row Landing page, Implementation decision 8). User decision
  2026-12-21: static page on free hosting, independent of the PC; 0 zł.
- Depends on T-0842 (the public game URL and `docs/ONLINE_HOSTING.md`). Low priority in the block.
- Hosting: Cloudflare Pages free plan (`*.pages.dev`), deployed by the user (drag-and-drop upload or `wrangler`);
  static only, files under 25 MiB - the trailer is embedded from a video host, never uploaded. The trailer is parked
  (QUEUE "Excluded"): leave a clearly marked slot with a still image or the title instead.
- Legal: **no FFG artwork, card images or faction art** on this public page (they stay behind login, plan decision
  8). Text, the project's own logo / typography and colours only.
- The page lives outside the app bundle: `landing/` at the repo root, plain HTML + CSS, no build step, no external
  trackers or fonts from third-party CDNs (self-host or system fonts).
- Configurable values in one place at the top of the HTML: game URL, play hours text, trailer embed URL (empty =
  slot hidden).
- Visual language consistent with the main menu (`frontend/src/pages/MainMenu.*`, `frontend/src/ds/STYLE.md`),
  12 px floor, readable at 375 px wide (phones) and 1920 px.
- Designer authority for this ticket extends to `landing/**`.

## Steps

1. Baseline: screenshot the main menu for reference.
2. `+landing/index.html`, `+landing/styles.css` (and local assets under `landing/`) - the page.
3. `docs/ONLINE_HOSTING.md` - "Landing page" section: how to deploy `landing/` to Cloudflare Pages and where to change
   the game URL / hours.
4. Verification shots at 375 px and 1920 px; paths in `## Result` for the user.

## Done when

- Observable behaviour: opening `landing/index.html` locally shows the finished page; "Play" points to the configured
  URL; no FFG art.
- Test: verification shots reviewed by the user.
- Guard: no file over 25 MiB in `landing/`; no third-party requests (check the HTML for external URLs other than the
  game URL and the video embed).

## QA

```bash
git ls-files --others --exclude-standard landing
git diff --stat docs
```

## Out of scope

- The trailer itself; deploying on the user's Cloudflare account (the user does it); any change in `frontend/src`.
