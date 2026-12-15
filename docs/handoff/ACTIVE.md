## Stan
Block 84/85 orchestrator session paused 2026-12-15 at ~80% Claude usage. HEAD `37cd151b`, 26 commits since `aa9bffce`; three tickets in flight uncommitted (T-0564, T-0585, T-0592), Block 85 tickets T-0612..T-0620 untracked. Next session: fresh orchestrator from this file + `docs/tickets/QUEUE.md`; first review + commit the three in-flight tickets.

## Zrobione
- Committed Block 84: T-0610 (step 1 + menu DS), T-0562, T-0597, T-0591, T-0575, T-0605, T-0606 (+ addendum PG-33..PG-40), T-0576, T-0563, T-0579, T-0603, T-0611, T-0580, T-0581, T-0578, T-0577 (`+src/core/settle_labels.py`, 7 routers + engine), T-0583, T-0584; portraits `3488c34f`/`4ce7b38d`, ticket files `95f88817`.
- In flight (uncommitted, read each ticket `## Result`): T-0564 designer attempt 2 (`TechnologyOverlay.*`; reviewer approved attempt 1, Opus findings: cue over tiles, 60 px empty band, compact header >= 300 px tree at 1366 with banner); T-0585 builder (feed lines, `ActivityPanel/*`); T-0592 builder (setup core, big, full non-engine suite in its QA).

## Do zrobienia
- Review + commit T-0564, T-0585, T-0592 with their ticket files; commit untracked `docs/tickets/T-0612..T-0620*.md`; write the Block 84 section at the end of `docs/PROGRESS.md` (not there yet).
- Rest of Block 84: backend T-0593; FE builders T-0602 (after T-0585 + T-0593), T-0569, T-0588 -> T-0589, T-0594 -> T-0595; designers (Opus Medium, one at a time) T-0565, T-0566, T-0567, T-0568, T-0570, T-0571, T-0572, T-0607, T-0608, T-0609, T-0582, T-0586, T-0587, T-0590, T-0596.
- Block 85 (QUEUE Block 85 notes): T-0612 -> T-0615, T-0613, T-0617; scribe T-0616 then STOP for user approval (T-0619/T-0620 blocked); designers T-0614, T-0618.
- Then T-0574 re-sweep + `uv run python -m src.audit` + `uv run python -m src.audit.gate --write` (red rows -> handoff findings). NO T-0257.
- Director follow-ups: stacked reaction banner 223 px on strategy-card pauses (T-0563); technology shell imports private `@/ds/FullscreenWindow.module.css` classes — export a scene-shell class from ds (T-0564 review); `_KEEP_BOT_KINDS` in `src/core/cooperative.py:90` could move to `settle_labels` (T-0577); `Transmission.tsx` jumps to first channel when the visible DS channel is removed (T-0610 nit); T-0579 nits (plain-wheel pan leaves the activation bubble at a stale point; `void confirmAndActivate` swallows rejections).

## Decyzje
- User 2026-12-15: designers stop at ~80% usage then handoff.
- User 2026-12-15: T-0611 arrows by the quote + whole quote fades; T-0578 decisions live in `docs/UI_DECISIONS.md`, AGENTS/CLAUDE only the planet sentence (both git-ignored, not in git); Milty preview/draft findings PG-33..PG-40 folded into T-0609 (20 findings).
- Between T-0592 and T-0594 the in-game setup window is broken — no manual new game; backend restart before manual play: T-0576/T-0603, T-0577, T-0583, after T-0592/T-0593 commits, and T-0612/T-0615.
- User's uncommitted work in the tree — NEVER stage or revert: `frontend/src/entities/lore/{dsFactionLore.ts,factionLore.ts,useLoreUnlock.ts}`, `frontend/src/domains/player/components/PlayerTab/board/LoreButton.*`, `frontend/src/domains/setup/{FactionBackdrop.*,preview/FactionPreview.tsx}`, `.opencode/agents/*.md`, `docs/tickets/README.md` (portraits already committed).

## Otwarte pytania
- Move T-0607/T-0608/T-0609 (menu, public pages, lobby/Milty look) ahead of the in-game designer tickets? Asked, unanswered; blocks the designer lane order.

## Pliki
docs/handoff/ACTIVE.md
docs/tickets/QUEUE.md
frontend/src/domains/technology/TechnologyOverlay.{tsx,module.css,test.tsx}
frontend/src/domains/game-shell/components/ActivityPanel/{ActivityPanel.tsx,ActivityPanel.module.css,ActivityPanel.test.tsx,Named.tsx,describeActivity.tsx,describeActivity.unitHints.test.tsx}
src/core/{game_setup.py,game_state.py,faction_setup.py,actor.py,settle_labels.py}, src/api/{bot_http.py,routers/setup.py,schemas/setup.py}, src/engine/{legal.py,actions.py}, tests/** (T-0592)
docs/tickets/T-0564-*.md, docs/tickets/T-0585-*.md, docs/tickets/T-0592-*.md, docs/tickets/T-0612-*.md..T-0620-*.md (untracked)
