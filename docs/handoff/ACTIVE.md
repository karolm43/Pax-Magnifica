## Stan
Orchestrator paused 2026-12-15 on low Claude usage; HEAD `82dc8f09`. T-0585/T-0592 committed; T-0593, T-0612, T-0564 uncommitted in status `review`. Next session: reviewer + own QA + commit T-0593 and T-0612; T-0564 needs an Opus screenshot check. Backend restart needed (setup routes changed).

## Zrobione
- Committed T-0585 `f1a5d14a` (feed kind icon, unit hints), T-0592 `82dc8f09` (setup HOME stage core; `/setup/home` replaces `/setup/custodians` + `/setup/reveal-objectives`).
- Uncommitted, `review`, NOT reviewed: T-0593 (`src/api/web_setup.py`, `src/core/activity.py`, `frontend/src/entities/data/types.ts`, `ActivityPanel/describeActivity.tsx` + new `describeActivity.setup.test.tsx`, `tests/test_web_data.py`, `tests/test_activity.py`; builder QA 256 pytest / 189 vitest green) and T-0612 (`src/core/models.py`, `src/api/schemas/setup.py`, `src/api/routers/game.py`, `frontend/src/api/useNewGame.ts`, `tests/test_api.py`; 145 passed).
- T-0564 designer attempt 2 in tree status `review`, uncommitted; needs Opus screenshot check.

## Do zrobienia
- Reviewer + own QA on T-0593 and T-0612, commit each with its ticket file; commit untracked `docs/tickets/T-0612..T-0620*.md`.
- Backend restart for manual play. In-game setup window broken until T-0594 (`frontend/src/api/useBoardEditor.ts:1193,1201` still calls removed routes).
- Non-designer order: after T-0593 -> T-0594 -> T-0595, T-0602; after T-0612 -> T-0615 -> T-0616 (STOP for user approval), T-0613. T-0617 waits for user's `LoreButton.*` commit; T-0569, T-0588/T-0589 wait for designer tickets.
- Director to ticket pre-existing failures on clean HEAD (temp worktree, not from T-0592): `tests/test_presence.py::test_a_lobby_member_without_a_seat_relays_nothing`; `tests/test_pax_literal_guard.py::test_every_occurrence_is_classified_with_its_count` (emelpar reads in `src/core/milty_slices.py`); `tests/test_pax_no_mod_names.py::test_every_pax_source_carries_the_pax_badge` (uncharted_space badge).
- Nits: T-0592 lacks direct tests for exact-total mismatch, non-home planet, Ready twice, HOME-state save round trip; `SetupActorRequest` unused. T-0585 unit hint shows base unit, not owned upgrade.
- Carry-forward director follow-ups: T-0563 banner 223 px on strategy-card pauses; T-0564 tech shell imports private `@/ds/FullscreenWindow.module.css` classes + lacks selected-technology screenshot; `_KEEP_BOT_KINDS` (`src/core/cooperative.py:90`) -> `settle_labels` (T-0577); `Transmission.tsx` jumps to first channel on channel removal (T-0610); T-0579 nits (wheel pan stale activation bubble; `void confirmAndActivate`); collapsed Decisions pill (`frontend/src/domains/offers/AbilityPrompts.module.css:212-216`) can touch scene-window header (small designer ticket).
- Then T-0574 re-sweep + `uv run python -m src.audit` + `uv run python -m src.audit.gate --write`; NO T-0257. Block 84 section in `docs/PROGRESS.md` not yet written.

## Decyzje
- User 2026-12-15: no designers while Claude limit is low; only builder/scribe lanes.
- Between T-0592 and T-0594 in-game setup is broken — no manual new game.
- Still valid: T-0611 arrows by quote + whole quote fades; T-0578 decisions in `docs/UI_DECISIONS.md`, AGENTS/CLAUDE only the planet sentence (both git-ignored); Milty PG-33..PG-40 folded into T-0609; designer lane keeps normal order.
- Never stage or revert user's uncommitted work: `frontend/src/entities/lore/{dsFactionLore.ts,factionLore.ts,useLoreUnlock.ts}`, `frontend/src/domains/player/components/PlayerTab/board/LoreButton.*`, `frontend/src/domains/setup/{FactionBackdrop.*,preview/FactionPreview.tsx}`, `.opencode/agents/*.md`, `docs/tickets/README.md`.

## Otwarte pytania
- None blocking. ⚠️ ASSUMPTION: priority of the pre-existing PAX/presence failures vs Block 85 is unconfirmed.

## Pliki
docs/handoff/ACTIVE.md; docs/tickets/{T-0593,T-0564}-*.md (modified); docs/tickets/T-0612-*.md..T-0620-*.md (untracked)
T-0593/T-0612/T-0564 source+test files listed in `## Zrobione`; frontend/src/domains/technology/TechnologyOverlay.{tsx,module.css,test.tsx} (T-0564)
frontend/src/domains/setup/FactionBackdrop.{tsx,module.css}, .../FactionBackdrop.test.tsx, frontend/src/entities/lore/useLoreUnlock.ts (user, uncommitted)
