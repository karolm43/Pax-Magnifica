---
id: T-0843
title: Static landing page on free hosting - title, trailer slot, "Play" button, play hours
status: done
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

## Progress

- 2026-12-23: started. Baseline of the main menu: existing shot `fuzz_reports/visual/T-0744/menu-2560x1440-pax-off.png`.
- Fonts: Ambroise Firmin, Handel Gothic and Slider are commercial or of unknown licence, so they stay out of `landing/`.
  Replacement: OFL faces from the `@fontsource` npm packages.
- First run was blocked: the designer role could not write to `landing/`. The user added the edit permissions the same day. Built since.
- Font candidates are unpacked in `C:\Users\Karol\AppData\Local\Temp\opencode\landing-fonts\`, all under SIL OFL 1.1: IBM Plex Sans for
  text (same face as the game); Libre Bodoni, Bodoni Moda or Playfair Display for the title, still to be compared by eye.
- Design, ready to build:
  - Near-black plain ground, one gold. Right column as in the main menu: title in the gold gradient, rule, tagline, pitch, a gold
    hexagonal Play plate, play hours. Left: a hexagonal star chart drawn from code (SVG), whole and unclipped. One column on a phone.
  - With a trailer, its frame stands over the dimmed chart. The page is balanced in both states.
  - No JavaScript. One marked settings block in the HTML holds `href` of Play, the hours text and `src` of the trailer, all empty.
    CSS shows Play only when `href` starts with `http`, otherwise "Not open yet" with no link. Empty hours show "Not set yet".
    An empty `src` hides the frame, so no request leaves the page.
- Done: page, fonts with licences, docs section, shots at every size, QA. The user accepted the look; review round 1 is
  answered in `### Attempt 2`.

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

## Result

**Look at it:** open `landing/index.html`. As delivered, all three settings are empty.

**Shots for the user** in `fuzz_reports/landing/`, each at `375x812`, `1366x768`, `1920x1080` and `2560x1440`:

- `unset-<size>.png` - as delivered: "Not open yet", "Not set yet", no trailer.
- `set-no-trailer-<size>.png` - address and hours filled in, trailer slot empty.
- `set-trailer-<size>.png` - the same with a trailer; "Test video" is a local stand-in, not a real video.
- Extra: `focus-1920.png` (keyboard focus), `*-1920x1080-nojs.png` (no JavaScript, reduced motion), `set-trailer-900x700.png`,
  `set-trailer-320x640.png`.

The address `game.example` and the hours in the shots are test values; they are not in the files.

**Files**

- `landing/index.html` (settings block), `landing/styles.css`, `landing/chart.svg` (own drawing from code), `landing/icon.svg`.
- `landing/fonts/`: Bodoni Moda 800 for the title and IBM Plex Sans 400 / 600 for text, both **SIL Open Font License 1.1**, with
  `OFL-bodoni-moda.txt` and `OFL-ibm-plex-sans.txt` beside them. Bodoni Moda 800 was the closest by eye to the menu title.
- `docs/ONLINE_HOSTING.md`, section "Landing page".

**Own look at the shots:** nothing clipped, no sideways scroll, and one screen without scrolling from 900x700 up. Fixed on the way:
the note about offline hours showed while no hours were set, a frame line round the trailer lost its right edge at 1366x768 (line
removed), and short lines wrapped unevenly on phones.

**QA output**

```text
git ls-files --others --exclude-standard landing
landing/chart.svg
landing/fonts/OFL-bodoni-moda.txt
landing/fonts/OFL-ibm-plex-sans.txt
landing/fonts/bodoni-moda-latin-800-normal.woff2
landing/fonts/ibm-plex-sans-latin-400-normal.woff2
landing/fonts/ibm-plex-sans-latin-600-normal.woff2
landing/icon.svg
landing/index.html
landing/styles.css

git diff --stat -- docs/ONLINE_HOSTING.md docs/tickets/T-0843-static-landing-page.md   (before this section was written)
 docs/ONLINE_HOSTING.md                     | 26 ++++++++++++++++++++++++++
 docs/tickets/T-0843-static-landing-page.md | 30 +++++++++++++++++++++++++++++-

External URLs in html, css, svg
index.html:28 https://www.youtube-nocookie.com   (example in the settings comment)
chart.svg:1   http://www.w3.org                  (SVG namespace, not a request)
icon.svg:1    http://www.w3.org                  (SVG namespace, not a request)

Files over 25 MiB: 0      Total: 145128 bytes
```

Plain `git diff --stat docs` also lists `docs/UI_DECISIONS.md` and the T-0879 ticket; those belong to the parallel builder.

- Browser, from `file://`: 21 runs (three states; six sizes, plus one without JavaScript). No console errors, all fonts loaded, no
  text under 12 px. No request left the page without a trailer; with one, only the trailer address was requested.
- Served from `/some/sub/path/` on a free port: every file 200, and no link on the page while the address is empty.
- No script in the page. No hit for the user's name, e-mail, `ts.net` or a local path in the text files.

**Skipped:** frontend and backend QA (nothing changed there), a real video embed, a real upload to Cloudflare, browsers other than
Chromium, a measured contrast check (the text colours come from the game's tokens).

**For the user to know**

- The filled-in game address contains the PC and tailnet name. It is public on the page, and in the repo if that file is committed.
- Cloudflare now recommends Workers Static Assets for new sites. Its docs still describe the Pages drag-and-drop upload, so the
  section follows the plan's decision for Pages.

### Attempt 2

**The user accepted the look on 2026-12-23 ("jest super").** This round changes only how hand-typed settings are read.

- `landing/styles.css:146-151,182`: Play shows when the address contains `://`; the trailer when it contains `https://` in any letter
  case. The rules for "Not open yet" and the dimmed chart use the same tests.
- `landing/index.html`, settings comment, and the table in `docs/ONLINE_HOSTING.md`: only the embed address works for the trailer, a
  watch or share link shows an empty frame; the hours stay on one line; no space or line break in the empty hours tag.
- Trailer frame: `allow="fullscreen; picture-in-picture; encrypted-media"` in place of `allowfullscreen`, which it covers. No sandbox.

Typed values in Chromium at 1920x1080, from `file://` (`requests` lists requests to other sites):

```text
empty            {"play":false,"notOpenYet":true,"linkTo":null,"trailer":false,"chartOpacity":"1","requests":[]}
leading space    {"play":true,"notOpenYet":false,"linkTo":"https://game.example/","trailer":true,"chartOpacity":"0.35","requests":["https://video.example/embed/test"]}
HTTPS://         {"play":true,"notOpenYet":false,"linkTo":"https://game.example/","trailer":true,"chartOpacity":"0.35","requests":["https://video.example/embed/test"]}
bare domain      {"play":false,"notOpenYet":true,"linkTo":null,"trailer":false,"chartOpacity":"1","requests":[]}
http:// trailer  {"play":true,"notOpenYet":false,"linkTo":"https://game.example/","trailer":false,"chartOpacity":"1","requests":[]}
valid            {"play":true,"notOpenYet":false,"linkTo":"https://game.example/","trailer":true,"chartOpacity":"0.35","requests":["https://video.example/embed/test"]}
```

**Same look:** all 18 shots were taken again and are byte-identical (SHA-256) to the accepted ones, every size and state.

**Side effect of `allow`:** opened from disk with no trailer set, Chromium now logs three harmless "Potential permissions policy
violation" lines in the console (attempt 1 had none). Served over HTTP the console stays clean, so the published page is not affected.

**Skipped:** a real video player, as in attempt 1.

### Orchestrator check

- Opus shot check: OK (`fuzz_reports/landing/` unset-1920x1080, set-trailer-1366x768, set-no-trailer-2560x1440, set-trailer-375x812). Accepted by the user 2026-12-23.
- Reviews (Muse Ember 1.1): round 1 both CHANGES_REQUESTED (hand-typed settings failed silently), round 2 both APPROVE. No wrong BLOCKER.
- Not checked: a real video, Firefox and Safari, a real Cloudflare upload (the user deploys).
