## Stan
Orchestrator session 2026-12-16 done: 19 tickets committed (T-0607..T-0641), QA green; `docs/PROGRESS.md` Block 87-89 entry committed with this handoff. Start the next block in a fresh session from this file.

## Zrobione
- Committed: T-0607 20e6036b, T-0643 91b7fdf0, T-0609 e48ffd41, T-0608 cb89b103, T-0632 2add1974, T-0633 49be02bd, T-0637 8b3d2d7a, T-0568 7a2deadb, T-0645 82da9fe6, T-0631 50f20a0d, T-0567 bfee502c, T-0570 120fdeca, T-0634 4f843545, T-0588 fdbff79e, T-0644 20a2e191, T-0638 59d09052, T-0639 eb6a4da3, T-0640 cbb31ab3, T-0641 da247c87.
- T-0641 regression at 1366: production panel squeezes hand dock, granted production frame ~80 px with controls out of sight; user decided to commit and fix it as the FIRST item of T-0642.

## Do zrobienia
- Designer lane (Astra, one at a time): T-0635 -> T-0642 (look + 1366 regression; after T-0641, T-0635) -> T-0636 (after T-0634, T-0588, T-0589) -> T-0571 -> T-0586 -> T-0618.
- Builders: T-0589 (pay with planets from hand; `ProductionPanelBody` has prepared-not-wired `togglePlanet`), T-0569 re-check (may close). Then T-0574 re-sweep (+ `e2e:flow` shots) and T-0257 nights, never together. T-0619/T-0620 stay blocked.
- Backend restart needed (T-0644 changed `src/core`).
- Fix reviewer name: `AGENTS.md:146-147` and `.opencode/agents/orchestrator.md:2,53` still say SubQ (user granted edit; not applied).
- Director backlog, not ticketed: 13 NEW findings in `docs/audit/2026-12-16/INGAME_REVIEW.md` (IG-01/02/03/10/11/12/13/15/18/19/20/21/22); `ClaimableObjectivesBanner` covers HUD during council (T-0568); Sabotage reaction banner overlaps top bar at 1366 and reaction card texts clipped in HandCard/HoldControls (T-0567); private `@/ds/*.module.css` imports in tutorial/network/settings (MenuModal) and production/exploration/codex tests (T-0631); collapsed hand dock wraps faction name at 1920 (T-0636).

## Decyzje
- Reviewer = Muse Ember 1.1 (`.opencode/agents/reviewer.md` changed by user); docs still say SubQ.
- Astra trusted with the look; designer lane runs without waiting for the user; Opus shot check stays.
- Port rule: designer shot runs and `e2e:flow` share :8100/:5273 - workers check, never kill.
- T-0570 took a 3rd round (one-line token fix), over the 2-round rule, noted in its ticket.

## Otwarte pytania
- None blocking. QUEUE.md holds this session's status updates mixed with the director's parallel Block 88-89 edits (T-0646..T-0657 untracked) - left uncommitted for the director.

## Pliki
docs/handoff/ACTIVE.md (rewritten)
docs/tickets/QUEUE.md + 10 ticket files (modified, uncommitted, not ours)
docs/tickets/T-0635, T-0636, T-0646..T-0657 (untracked, not ours)
frontend/public/faction_portraits/** (untracked, not ours)
