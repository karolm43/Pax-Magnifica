# Handoff: night session of 2026-12-25 (closed 2026-12-25, 11:00)

Nothing is running and nothing is half done. Start a new session from this file plus `docs/tickets/QUEUE.md`.

## Done, in `main` (14 tickets, not pushed)

| Ticket | What the player gets |
|---|---|
| T-0908 | every reaction is asked in the Decisions panel, one notice at the top says what happened; battle, invasion and agenda no longer move; a solo game is always shown from the person's side |
| T-0882 | play, create lobby, room with the real map, faction preview, home setup, online tables, login in one style |
| T-0918 | Player page like the printed faction board |
| T-0889 | menu on another player's portrait, promise cards, proposals with Agree / Decline / Change |
| T-0907 | Activity names the component really used (Ssruu as Captain Mendosa) and explains it on hover |
| T-0919 | planets and stations in their real shape |
| T-0841 | history of finished games in the online lobby |
| T-0884, T-0895 | online tables: login limits, no taking over of seats or running games, a sleeping client does not stop the table, links die with a kick or block |
| T-0916, T-0915 | payments that match what is offered (Titan Prototype, expedition, Indoctrination, ...), four small old bugs |
| T-0917, T-0920, T-0923 | engine notes for the animations, Playwright from a clean server, default map from the server |

**The backend needs a restart**, then refresh the page.

Last full run, on the tree that is now `main`: pytest 13429 passed; vitest 4918 passed plus the two `src/pages/fx*Views` files, which load only in `main`; tsc, eslint, ruff, mypy, build clean; Playwright `window-slots`, `tactical-flow`, `network-game`, `promises`, `solo-game` green (`solo-game` after its own wait was made longer).
**Not run:** the whole `npm run e2e` on the merged code, the audit and visual Playwright configs that T-0908 edited, a real Tailscale Funnel.

## Waiting for the user

1. **Animations, part 2 of T-0148** (GPT-6.3 Astra; `..\pax-anim-lane`, branch `anim-lane`, 4 commits not in `main`): `http://127.0.0.1:5290/dev/fx` (servers stopped, start them first). First `?fx=hero:mahacthero`, `?fx=signature:promissory_notes:terraform`, `?fx=signature:breakthroughs:muaatbt`. Stills: `..\pax-anim-lane\frontend\test-results\T-0148\index.html`.
   Start: two PowerShell windows:
   `cd C:\Users\Karol\Desktop\pax-anim-lane; uv run python scripts/e2e_server.py --port 8120`
   `cd C:\Users\Karol\Desktop\pax-anim-lane\frontend; $env:CUSTODIAN_BACKEND='http://127.0.0.1:8120'; npm run dev -- --host 127.0.0.1 --port 5290 --strictPort`
2. **Screens before the game** (T-0882): start a game, or `..\pax-game-screen-proto\frontend\test-results\T-0882\`.
3. **Player page** (T-0918): `..\pax-game-screen-proto\frontend\test-results\T-0918\`. Choose: ordinary unit boxes with steel lines (now) or lines in the player's colour.
4. **History of games**: a player removed from a private table before its end does not see that game. Default: stays so.
5. Still open from before: listen to `warSunArrive-1.ogg`.

A "no" to 1, 2 or 3 is a new design round.

## Next tickets

1. **T-0909** (designer, Opus High): the look of the notice, the Decisions panel and Activity. Worktree `..\pax-game-screen-proto`; merge `main` into it first.
2. **T-0905** (builder): Nekro takes its 3 command tokens in a plain window. Then T-0911, T-0922, T-0924, one after another, all in `frontend/`.
3. **T-0921** (builder, `..\pax-backend-lane`): an admin at somebody else's table sees hidden cards today. **Before anybody plays online with friends.**
4. After the user's yes to T-0148: merge `main` into `anim-lane` (56 commits behind), both reviews without findings about taste, paste the texts from the ticket's `## Result` into `docs/rules/R64.md` 64.5 and `docs/ANIMATIONS_LORE.md`, full run, merge.
5. Then `## Order` of `QUEUE.md`: T-0866, the whole `npm run e2e`, a full game by the user.

## How the work runs

- Models: `QUEUE.md`, Models (builders DeepSeek V4.1 Flash, reviews Muse Ember 1.1, Opus High for heavy tickets and the designer, Opus Medium when a cheap model is out of limit). The Claude 5-hour limit stopped two workers once in the night; resuming them with the same session worked.
- The rules of `## Night run` in `QUEUE.md` are written up to the morning of 2026-12-26; ask the user whether they still hold.
- Closing a ticket: both reviews APPROVE, its QA, commit on the branch, merge `main` in, full pytest (only if `src/` changed) and vitest there, `git merge --ff-only` in `main`, then in `main`: `test_demo_map`, `test_ds_codex_mirror`, the two `src/pages/fx*Views` files.
- `main` is the user's running game: no builder works there, never touch :8000, :5173 or `saves/`. Keep the untracked `scripts/ui_refactor_dev.mjs` in `..\pax-t0877` and `..\pax-game-screen-proto`.
- All worktrees are clean; every branch except `anim-lane` is fully in `main`. Merge `main` into a worktree before the next ticket starts there.
- Known red under load, green alone: `tests/engine/test_bot_runner.py` ("max steps", three times so far), `test_serve_public[hiccups]`, `src/domains/battle/manoeuvres.test.ts` (5 s). All in the backlog.
- `AGENTS.md` (Window layout) has the new rule of T-0908; the file is not in git.
