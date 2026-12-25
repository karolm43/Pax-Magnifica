# Handoff 2026-12-25 18:20: `orchestrator` finishes five tickets, then `director`

## Stan
`main` at 1aee0064. Five tickets sit in worktrees under `C:\Users\Karol\Desktop`, **ALL UNCOMMITTED: never clean, reset or stash them**. The user accepted the looks, except T-0948 in the game.

## Do zrobienia
Start fresh worker sessions; do not resume long ones. Read each ticket's `## Result` and `git status` in its worktree first.
- **T-0932** online tables, `pax-backend-lane` (`backend-lane`): ponytail APPROVE; Attempt 3 fixes the one SHOULD_FIX (links from "Invites" lack `table=`). Next: short `reviewer` re-check of Attempt 3 only, commit.
- **T-0944** speaker reveals, `pax-notes-lane` (`notes-lane`): builder on last corrections (no spoiler in Activity, guide waits, singular/plural). Next: both reviews (none done), commit. After T-0909 is merged, add the `notices.ts` case from its `## Result`.
- **T-0948** sharp tokens, Council Keleres tiles 92new/93new/94new, trait combos, `pax-planets-lane` (`planets-lane`): builder wires them, preview 5383/8210. Next: user looks at the preview, both reviews, commit. At merge copy `assets/tokens_hd` and the new Keleres tiles into main's git-ignored `assets/`.
- **T-0949** eleven animations, `pax-anim-lane` (`anim-lane`): both reviews CHANGES_REQUESTED (round 1), `### Attempt 2` on `openai/gpt-6.3-astra#high`. Next: both re-check, no taste findings; check The Icon, Ahk Ravin and Sundered with a large fleet on the real GPU; commit; put the doc texts from `## Result` (R64, ANIMATIONS_LORE, ANIMATIONS_PLAN) in main.
- **T-0909** notice, Decisions, Activity, `pax-game-screen-proto` (`ui-refactor`): look accepted; designer finishes "Fire barrage" not gold while a reaction is open, tests, STYLE.md, UI_DECISIONS.md. Next: both reviews, commit.
- **Then**: merge the ready lanes together; ONE full run (pytest incl. test_game_records, test_request_limits, test_public_mode, test_tables; vitest; build; e2e solo-game, network-game, window-slots); merge to main; vitest fxGeometryViews + fxSheetsViews in main; `docs/PROGRESS.md`, `docs/tickets/QUEUE_HISTORY.md`; tell the user to restart the backend. No push.
- **Director** (QUEUE backlog): 1. the documentation problem, first topic, the user is worried about it; 2. sharp card backs on all cards; 3. the PAX rulings below. Then the runnable queue: T-0911, T-0933, T-0937, T-0945, T-0934, T-0866.
- **On a quiet machine**: "Start game" to board (T-0924), bug report seconds (T-0922), frame times of HD tiles (T-0943).

## Decyzje
- DeepSeek/Muse limit is out until about Monday midnight: `claude-agent/opus#medium` for builder, reviews, scribe, briefer, explore, rulings; `claude-agent/opus#high` for heavy/security tickets and designer.
- `.opencode/opencode.json` is changed on purpose in main and eight worktrees: never commit it, no `git add -u`. When the limit is back the user runs `git checkout .opencode/opencode.json` in each. Never commit `scripts/ui_refactor_dev.mjs`.
- One full test run at a time; workers test only changed files, `-n 2` / `--maxWorkers=2`. No new ticket before the director talk.

## Otwarte pytania
- PAX: Preservation price of two-trait planets; Judicial Abolishment with an empty agenda deck. Both wait for the user's ruling.
- Whether the workers finished their last attempts after 18:20: nie wiem, check the worktrees.

## Pliki
Main: `.opencode/opencode.json` (do not commit), `docs/handoff/ACTIVE.md` (this file, uncommitted). Ticket changes: `git status` in each worktree.
