## Stan
HEAD 19b96707. Block 2026-12-19 committed (T-0722..T-0734: lore follow-ups, slimmed queue, greedy bot as app tester). **T-0721** Step 2 (PAX corpus regen, `--clear-windows`) is RUNNING in background since ~10:10 — never edit `tests/engine/fuzz.py`/`driver.py` or frontend during the run.
## Zrobione
- Greedy bot: T-0727 Steps 1-4 `90eac0fb` (explore mode, default 0), T-0732 `588dab91` (novelty mode, `src/engine/signature.py`), T-0728 `23e5b882` (exhausted planets half, relics 8, fragments 1 -> always forge) in `src/engine/evaluate.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`.
- T-0734 `69ccb94b` `tests/test_api_double_submit.py`; T-0722 `4986ca91` `frontend/src/entities/lookup/relics.test.ts`; T-0723 `b2f4ce2a` `docs/LORE_STYLE.md`.
- T-0724 `6c6972b3`: 12 DS closers cut in `frontend/src/entities/lore/dsCardLore.ts` + `docs/audit/2026-12-19/DS_CLOSERS.md`. T-0725 `3b63cefb`: `docs/tickets/QUEUE.md` live-only, history in `QUEUE_HISTORY.md`.
- T-0726 Step 1 `5b3246f4`: `docs/audit/2026-12-19/GREEDY_PAX.md`; T-0726..T-0737 queue plan `7185051e`.
## Do zrobienia
- Wait for T-0721 PAX regen (command in `docs/tickets/T-0574-windows-resweep-and-gate-row-e.md` "Regeneration commands", `--clear-windows`; log `C:/Users/Karol/AppData/Local/Temp/opencode/t721/step2-pax-fuzz.log`; ~10/96 seeds after 1.5 h, 6p games 40+ min). Then flows regen, `npm run e2e:windows` (~3 h), `window_sheets.py`, eye review (3 non-Opus vision workers + Opus verifier), `docs/audit/2026-12-18/WINDOWS_VERIFY.md`, `gate_manual.json`, `uv run python -m src.audit.gate --write`.
- Blocked on that run (CPU / file locks): T-0729..T-0731, T-0733, T-0736, T-0726 Step 2, T-0727 Step 5. T-0735 (Schemathesis dev dep) needs the user first; T-0737 after T-0733..T-0736; T-0257 after T-0721 (never with T-0721/T-0736).
## Decyzje
- User 2026-12-19: greedy bot is an app tester first; explore/novelty modes default 0 for live games. Live server needs a restart to pick up `engine_config.json` changes.
- `cardLore.ts`/`paxLore.ts` stay user-curated; `dsCardLore.ts` only changed with user approval.
- `QUEUE.md` slimmed; never read `QUEUE_HISTORY.md` in full. Avoid PowerShell 5 `Set-Content -Encoding utf8` (adds BOM): edit files via Python `encoding="utf-8", newline=""`.
- T-0721 never with T-0257; no `frontend/src` writes during `e2e:windows`.
## Otwarte pytania
- T-0724: user verdict on the 12 DS endings — pending.
- T-0735: dependency veto (uv.lock changes the venv) not asked yet — blocks T-0735.
- T-0721: gate row E count unknown until the regen + e2e finish.
## Pliki
docs/handoff/ACTIVE.md, docs/PROGRESS.md, docs/tickets/QUEUE.md, docs/tickets/QUEUE_HISTORY.md, docs/tickets/T-0574-windows-resweep-and-gate-row-e.md
docs/audit/2026-12-19/GREEDY_PAX.md, docs/audit/2026-12-19/DS_CLOSERS.md, docs/LORE_STYLE.md, docs/rules/R65.md
src/engine/algorithms/greedy.py, src/engine/evaluate.py, src/engine/signature.py, assets/config/engine_config.json
tests/test_api_double_submit.py, tests/engine/test_greedy.py, tests/engine/test_signature.py, tests/test_engine_evaluate.py
frontend/src/entities/lookup/relics.test.ts, frontend/src/entities/lore/dsCardLore.ts
