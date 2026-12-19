## Stan
Block 10a (T-0574 fix block) done: all fixes committed, HEAD 169fdc85, 7 PAX stall seeds fixed. NEXT is **T-0721** (window sweep run 3 + gate row E, open) — cancelled mid Step 2 at this HEAD; restart from Step 2.
## Zrobione
- Commits: T-0717 cbb5ca97, T-0708 20ce7650, T-0709 3dede99d, T-0707 1ba9636a, T-0715 add591a8, T-0720 2ec85e11, T-0716 b58f74ab, T-0719 340eb0e2, T-0710 e6e93db3, T-0718 9d20c8e6 (state field `strategy_restore_active` -> server restart), T-0711 65159b68, T-0712 16563bf6, T-0713 169fdc85.
- T-0714 87b87985: `data-lw-*`/`data-lh-*` breakpoint buckets on `<html>`, guard `noWindowMediaQueries.test.ts`; never add raw width/height `@media`.
- PAX fuzz stall seeds 2, 24, 37, 44, 58, 84, 87 fixed by replay.
## Do zrobienia
- T-0721 (`docs/tickets/T-0574-windows-resweep-and-gate-row-e.md`), from Step 2: PAX regen (command in ticket Result "Regeneration commands", `--clear-windows`) — `fuzz_reports/windows/pax/` + `fuzz_reports/pax/` are PARTIAL (~10/96 seeds); backup of key counts (flows 175, official 187, pax 220) + index.json copies in `C:/Users/Karol/AppData/Local/Temp/opencode/t721/`. Background run, no foreground >10 min, no shell timeout.
- Then flows regen, `npm run e2e:windows` (~3 h), `window_sheets.py`, eye review (3 non-Opus vision workers + Opus verifier), `docs/audit/2026-12-18/WINDOWS_VERIFY.md`, `gate_manual.json`, `uv run python -m src.audit.gate --write`.
- Leads: Trade primary "Choose nobody" no-clipped-button at 1280; banner-top-slot x32 on agenda reaction keys (T-0713 Result; `fuzz_reports/windows/T0713/after-checks/`, `after2-checks/`). T-0711 residual planet-card clipping (Primor/Ordinian) + Quetzecoatl rules coverage warning at 1366.
- After T-0721: step 11 T-0257 night audit; gate row A leak (ALLOWED in `src/audit/card_sources.py`). Nits in `QUEUE.md`; also T-0710 `battleCenterLayout.test.tsx:217` container-type assertion, T-0712 `StrategyCardTable.module.css:23-25` comment overstates 324px clearance below 1473 layout px.
## Decyzje
- T-0721 never with T-0257; no `frontend/src` writes during `e2e:windows`.
- Designer: Astra limit hit in T-0713; fallback `claude-agent/opus#medium` works (pass model on the subagent call).
- LORE-1 CLOSED (user 2026-12-19, merge committed in `7091eadd`): T-0694/T-0695 cancelled. `cardLore.ts`, `paxLore.ts` stay user-curated (no edits unless the user asks); `dsCardLore.ts` only via T-0724. New tickets T-0722 (relics test), T-0723 (style guide), T-0724 (DS closers, user checkpoint) - see QUEUE Active Queue. Gate row A already 0.
## Otwarte pytania
- T-0721 verdicts (gate row E count) unknown until run 3 completes.
- ⚠️ ASSUMPTION: `t721` backup suffices to restore state if PAX regen fails — not verified.
## Pliki
docs/handoff/ACTIVE.md
docs/tickets/T-0574-windows-resweep-and-gate-row-e.md, docs/tickets/QUEUE.md
docs/audit/2026-12-18/WINDOWS_VERIFY.md, docs/audit/gate_manual.json, src/audit/card_sources.py
frontend/src/entities/lore/{cardLore,dsCardLore,paxLore}.ts, frontend/src/pages/home/portraitFraming.ts (FROZEN)
frontend/public/faction_portraits/bentor.png, bentor2.png (FROZEN)
