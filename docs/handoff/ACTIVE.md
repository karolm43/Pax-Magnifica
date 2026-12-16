## Stan
Orchestrator session 2026-12-16 (second) done: 14 commits from "Road to the base" + PAX 1.1 block; backend suite on HEAD green. Start the next block in a fresh session from this file + `docs/tickets/QUEUE.md`.

## Zrobione
- Committed: plan a2d04287, T-0589 9d2d2941, T-0648 913d6420, T-0635 45afc770, T-0657 0788daf6, T-0569 ccce3e0e, T-0646 41bfa4f2, T-0659 6ff54568 (+ticket 2d7a27bc), T-0647 8aad9fce, T-0649 9a56ef94, T-0656 part 1 4a9673a3, T-0658 f660700b, T-0642 910d5779, T-0650+T-0651 d51a45c1 (one commit, shared activity/guard/status files).
- QA on HEAD: full `pytest -q -n auto --dist worksteal` 11441 passed / 112 skipped; `ruff check src tests` + `mypy src tests` clean. QUEUE.md T-0569..T-0659: `done`, except T-0571, T-0586, T-0618, T-0636, T-0652..T-0655 open and T-0656 in-progress.

## Do zrobienia
- PAX 1.1 chain: T-0652 (Lucky Shot, ABS) -> T-0653 -> T-0654 -> T-0655 -> T-0656 steps 3-4 (+ `docs/PROGRESS.md` entry).
- Designer lane (Astra, one at a time): T-0636 -> T-0571 -> T-0586 -> T-0618. Then T-0574 re-sweep and T-0257 night audit - CPU alone, never together.
- Backend restart needed (core, assets, new hook point, `pax-1.1`; `pax-1.0` saves rejected and renamed `.broken` on startup).
- Known gaps/NITs: Overrule (PAX) only tactical-action gains (`docs/rules_pax/C_action_cards.md`); T-0596 residuals Backlog line; reviewer NITs: `MapHeaderSwitch.tsx` dead code, Council waiting pill may overlap open Events panel top-right, invasion overlay tab order vs visual (`order:-1`), DHW/FSN literals, stale docstrings `tests/test_compliance_sweep.py:838-839,860-861`.

## Decyzje
- Raise a Fleet (PAX 1.1) excludes only the scorer's own home (user 2026-12-16); T-0658 quote centred under the SHARED portrait frame - per-channel centring jumped up to 258 px (user: "centred under the faction").
- Wait for Astra over a Claude designer when the ChatGPT limit hits (user); orchestrator sets in-progress/review in QUEUE.md at start/hand-off (user noticed missing in-progress).
- Designer may edit `frontend/e2e/**` (AGENTS.md updated); T-0619/T-0620 superseded - user writes briefings.

## Otwarte pytania
- Reviewer model: previous handoff said Muse Ember 1.1, but `AGENTS.md:146` and `.opencode/agents/orchestrator.md:2,53` still say SubQ. ⚠️ ASSUMPTION which is current - needs user confirmation.

## Pliki
- docs/handoff/ACTIVE.md (rewritten); docs/tickets/QUEUE.md, docs/tickets/T-0650..T-0659; assets/config/pax.json, assets/data/*/black_spectrum.json, docs/rules_pax/**, docs/PAX_COVERAGE.md
- src/core/hooks/**, src/core/{objective_progress,objective_payment,agenda_phase,reaction_pause,activity,variants}.py; frontend/src/pages/home/{portraitFraming.ts,Transmission.module.css}, frontend/src/domains/setup/introDossier.ts
- not ours, uncommitted: frontend/playwright.config.ts, frontend/src/pages/home/BootOpening.tsx, start.ps1
