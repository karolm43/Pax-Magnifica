## Stan
Orchestrator session 2026-12-16 done: T-0612, T-0615, T-0564, T-0613, T-0614, T-0593, T-0594, T-0595, T-0602, T-0565, T-0616, T-0617 (+e2e fix), T-0621 committed with reviewer APPROVE, QA green, e2e 15/15; tree clean at `01defee1` (PROGRESS commit follows). Execution paused: user reviews with the DIRECTOR before more work; start the next block in a fresh session.
## Zrobione
- Committed: T-0593/T-0594/T-0595 (setup web-data, one-screen `GameSetupOverlay.tsx`/`HomeSetupPanel.tsx`, lobby drops starting-tech chooser), T-0612 (quotes+dossier), T-0613/T-0614 (intro spotlight), T-0615/T-0616/T-0617 (briefing parser+endpoint+guard, placeholders+drafts, `FactionBriefing.tsx` window + e2e close), T-0602 (DS legendary names in feed), T-0565/T-0564 (production/technology on scene shell), T-0621 (12 px floor), `src/api/lobby_draft.py`.
- User commits in range: lore `f242f243`, agents `18a1f6cd`, DS portraits `05332b76` (Ghemina, Ghoti, Gledge, Khrask).
## Do zrobienia
- NEW user principle 2026-12-16: symmetry and no jumping windows everywhere (setup window: long bar left, short right is wrong). Director: add to `docs/UI_DECISIONS.md`, add "symmetric / does not jump" criteria to T-0574 re-sweep, plan fixes for old windows; pass in every designer brief.
- Designer lane paused until that review: T-0566, T-0567, T-0568, T-0570..T-0572, T-0582, T-0586/7, T-0590, T-0596, T-0607..T-0609, T-0618. Builder lanes waiting on designers: T-0569, T-0588/T-0589. T-0257 / T-0574 night runs unchanged.
- T-0619/T-0620: the USER writes all briefings from `docs/briefing/drafts/` (lorem placeholders live in `docs/briefing/*.md`); owner stays `scribe` only because `tests/test_tickets.py` allows no "user".
- Director to ticket: Creuss globe shows tile label (`frontend/src/entities/lookup/planetTileArt.ts` assumes 345x299, `51_Creuss.png` is 416x386); public ds scene-shell composition (HOOK-CANDIDATE `TechnologyOverlay.tsx:21-27`); no selected-technology shot; dim over a battle under a granted production (SC-17/T-0569); `FactionBackdrop` `.paywallNotice` 0.88em / `.unlockBtn` can drop under 12 px (guard ignores em); home unit keys/limits duplicated client-side (`HomeSetupPanel.tsx:23-41`) — read from web-data; dead startingTech leftovers (`frontend/src/domains/network/setupSync.ts:86`, `src/api/routers/network.py:521`, `frontend/src/domains/setup/setupSteps.ts`); briefing guard checks neither filename vs frontmatter faction nor malformed-file 422; `FactionBriefing.tsx` imports `@base-ui` dialog directly; untriaged pre-existing failures (test_presence lobby member, pax literal guard emelpar, pax badge uncharted_space).
- Backend restart needed: setup routes, `lobby_draft`, briefing route.
- `docs/PROGRESS.md` is ~51 KB (rule: under 40 KB) - move the oldest blocks to `docs/archive/PROGRESS_ARCHIWUM.md` (scribe ticket).
## Decyzje
- User rejected scribe-written briefings (strategy advice was wrong); Obsidian gets its own briefing; user writes the rest.
- Spotlight shows only the second quote; lore quote stays on the roster card; "Taivra".
- 12 px floor fixed, not excepted. Keep `.opencode/` tracked (user committed it).
## Otwarte pytania
- Order after the user/director review (which tickets unblock first) is open — blocked on that review.
- ⚠️ ASSUMPTION: priority of the pre-existing failure triage vs Block 85 is unconfirmed.
## Pliki
src/api/{lobby_draft.py,web_setup.py,routers/game.py,schemas/setup.py}, src/core/{faction_briefing.py,activity.py,models.py,game_setup.py}
frontend/src/domains/{briefing/*,setup/*,production/*,technology/*}, frontend/src/entities/lookup/{planetTileArt.ts,planets.ts}, frontend/e2e/*.ts
docs/briefing/*.md, docs/briefing/drafts/*.md, docs/tickets/{QUEUE.md,T-0564..T-0621}*.md, .opencode/agents/*.md
