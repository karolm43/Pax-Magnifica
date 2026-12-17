## Stan
Orchestrator session 2026-12-17 done: block DS-0 (T-0676..T-0684) is committed on top of the user's menu/portrait commit 916ca0b5; unrelated PAX 1.1 / designer work runs in a parallel session and is not ours. Start the next block in a fresh session from this file + `docs/tickets/QUEUE.md`.

## Zrobione
- DS-0 all done (QUEUE.md rows marked `done`): T-0676 cb212cb7, T-0677 e1e7ff2f, T-0678 0238ec7e, T-0679 fb25dd7f, T-0680 8db466eb, T-0681 d8655c15, T-0682 37df4d05, T-0683 17a6e1fd, T-0684 5fa2fd91; T-0654 faction cards 8dfde839, T-0653 techs b7334f79 (parallel lane).
- DS Codex mirror: `scripts/gen_ds_codex.py` -> `frontend/src/entities/data/dsCodex.ts` + `assets/config/ds_codex.json`; 34 DS factions, PAX-only, read-only pages in `frontend/src/pages/public/codex/**`.
- DS lore in `frontend/src/entities/lore/dsCardLore.ts` (+ tests): abilities, breakthroughs, faction techs, promissory notes, leaders, units; lookup via `frontend/src/entities/lore/lookupLore.ts`.
- `docs/PROGRESS.md` entry for DS-0 being added by scribe (uncommitted so far).

## Do zrobienia
- T-0672 (designer, front of house + DS primitives, `docs/tickets/T-0672-surface-front-of-house-and-ds-primitives.md`) is unblocked by T-0677/T-0678 once T-0671 (designer lane, parallel session) is done.
- Parallel session in progress - do not touch its files: T-0653, T-0656, T-0668, T-0671 (uncommitted under `src/core/hooks/**`, `assets/data/{leaders,promissory_notes}/black_spectrum.json`, `frontend/src/domains/{battle,invasion,game-shell}/**`, `frontend/e2e/audit/**`, `docs/tickets/T-0655*`, `T-0668*`, `T-0671*`).
- Known gaps/NITs: T-0684 residual NITs in the ticket (uniform 2-line documents, a few tail-echo sentences); DS flagship/mech have no sprite art (generic sprite); T-0676 all 112 DS units mirrored (87 referenced).
- `tests/test_gen_lore_template.py` is red only because of the parallel session's uncommitted `docs/PAX_COVERAGE.md`; re-check after that commits. No backend restart needed for DS-0.

## Decyzje
- DS faction names carry the "The " prefix, data rule in `assets/config/ds_codex.json` (user 2026-12-17).
- DS faction pages reuse the official components; DS leader images = `assets/emojis/leaders/ds/*.png` (user 2026-12-17).
- DS lore follows the measured official style guide in T-0684: quotes in several shapes from that faction's DS_FACTION_LORE people; docs only for machine/corporate factions (user 2026-12-17).
- DS lore written with Muse Ember 1.1 + humanizer (user).

## Otwarte pytania
- `start.ps1` and `frontend/playwright.config.ts` are uncommitted; owner unknown (user or parallel session) - do not stage. ⚠️ ASSUMPTION (not ours).
- Earlier handoff asked: reviewer model Muse Ember 1.1 vs `AGENTS.md:146` / orchestrator.md saying SubQ - still unconfirmed, nie wiem.

## Pliki
- docs/handoff/ACTIVE.md (rewritten)
- docs/tickets/QUEUE.md, docs/PROGRESS.md (uncommitted, scribe/orchestrator)
- scripts/gen_ds_codex.py, assets/config/ds_codex.json, frontend/src/entities/data/dsCodex.ts, tests/test_ds_codex_mirror.py
- frontend/src/entities/lore/{dsCardLore.ts,dsCardLore.test.ts,lookupLore.ts,cardLore.ts,dsFactionLore.ts}
- frontend/src/pages/public/{CodexPage.tsx,codex/**}, frontend/src/domains/setup/{FactionSummary.tsx,factionComponents.ts,factionVariants.ts,preview/FactionPreview.tsx}
- not ours, uncommitted: start.ps1, frontend/playwright.config.ts + parallel session files listed in `git status`
