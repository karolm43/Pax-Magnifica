# PAX night run — brief for a NEW orchestrator (2026-12-06 morning)

Talk to the user in Polish. Never push. Do not resume the night session; the memory is the tickets and
`docs/tickets/QUEUE.md` (read it first — it has the full status, the per-batch rules and the review lessons).

## Stan
- DeepSeek (OpenCode Go) limit ran out ~02:00; one fix round finished on Claude Sonnet afterwards.
- PAX DLC look shipped: `PaxDlcTile` + star-crowned `PaxIcon` + card marks (T-0081, `fd1ae557`).
- 13 PAX card batches committed and closed after a DeepSeek review + fix round each (T-0108..T-0113, T-0115,
  T-0117, T-0118, T-0120..T-0124) plus T-0127 (settle-label guard). ~16 cards are honestly `partial`.
- **Working tree is dirty on purpose:** T-0114 review fixes (half) and T-0125 (half) — see QUEUE.md "Interrupted".
  Do not commit or revert those hunks by hand; resume the two builder sessions named there after the DeepSeek reset.

## Do zrobienia (in order)
1. After the DeepSeek reset: resume `ses_db71dc0b1ffe9nj4ZVXiiEIvJf` (T-0114 fixes) and `ses_db6f0251bfferTHrKtXSLmENjm`
   (T-0125) with "continue from the working tree, then commit own hunks"; review T-0125 with `reviewer`.
2. Then T-0116 (mechs + breakthroughs), T-0119 (notes), T-0126 (heavy Absol agendas) — tickets ready.
3. Morning Claude review (Sonnet) of the shared-mechanic commits — list in QUEUE.md; ask the user for the usage % first.
4. New ticket: Tyrant's Lament / Plenary Orbital missing from `unit_catalog.PLACEMENT_BY_BASE_TYPE`.
5. Regenerate `docs/PAX_COVERAGE.md` once the tree is clean and commit it.
6. Then the partial-card mechanics list (QUEUE.md "Follow-ups").

## Decyzje (this night)
- Gap policy: PAX text silent ⇒ closest official rule / ruling of the official card, recorded in each ticket's
  `## Decisions for review` for the user. A card with an un-automated clause is `partial`, never `coded`.
- Retreat exists only in space combat (Antimass Deflectors PAX penalty).
- Expand Borders / Subdue the Galaxy PAX: only YOUR home system and The Fracture are excluded.
- Space Dock II "treated as home": only during the owner's turn, only via `board_graph.is_home_for_player`;
  global home sets stay the true home.
- Galactic Crisis Pact: the top voter's primary is instead of the free secondary.
- Top-voter tie: the speaker decides after the count-reaction window (vote-changing cards resolve first).
- Self-Assembly Routines capture is an explicit offer; PAX Bioplasmosis moves all ground forces (mechs too).
- Builders commit per batch locally after green QA (user consent 2026-12-05); never push.
- Claude fallback: Sonnet builders, one at a time, 1-2 batches max.

## Otwarte pytania (for the user)
- Every ticket's `## Decisions for review` (the readings made overnight).
- Support for the Throne vs VP lost to Absol agendas (T-0119).
- BSP: Shard per-copy identity is done; DMZ attaches from PAX data (accepted).

## Pliki
docs/tickets/QUEUE.md
docs/tickets/T-0114-pax-faction-technologies.md
docs/tickets/T-0125-pax-absol-laws-with-tokens.md
docs/tickets/T-0116-pax-mechs-and-breakthroughs.md
docs/tickets/T-0119-pax-promissory-notes.md
docs/tickets/T-0126-pax-absol-heavy-agendas.md
docs/rules/R67.md
docs/PAX_COVERAGE.md

## Parallel session (do NOT stage)
`docs/ANIMATIONS_PLAN.md` (if still modified), `tmp_cmd_scan*.py`.
