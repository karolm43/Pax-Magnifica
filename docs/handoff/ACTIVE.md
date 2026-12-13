## Stan
Block 78 cz. 1 domknięta; HEAD `5a969c87` (T-0500). Wdrożone T-0484..T-0502 wg `docs/tickets/QUEUE.md`; niezacommitowany wpis block 78 cz. 1 w `docs/PROGRESS.md` — orchestrator commituje go razem z tym plikiem.
## Zrobione
- `2acfaa6b` plan T-0484..T-0502; potem T-0489 `64746e2b`, T-0490 `e16b0734`, T-0486 `3033a794`, T-0488 `c45c0c87`, T-0487 `0fc029b7`, T-0502 `c251ae01`.
- T-0484 `9d2fcd72`, T-0491 `184a506d`, T-0492 `fbd0075c`, T-0485 `54fd6252`, T-0493 `cec6c7d6`, T-0501 `909dc759`, T-0500 `5a969c87`.
## Do zrobienia
- Nowa sesja orchestratora z `docs/tickets/QUEUE.md`: designery T-0494 -> T-0495 -> T-0496 -> T-0497 -> T-0498 -> T-0499, po jednym (każdy odkłada visual check).
- CPU: T-0500 narrowed sweep `AUDIT_ONLY=reactionPause,heldPlay npm run e2e:windows` w `frontend/` + odroczone visual checks T-0491..T-0499 @1366x768/1920x1080.
- T-0501 smoke: `PLAYTEST_GAMES=pax-3p npm run e2e:playtest` + `uv run python scripts/playtest_sheets.py`; potem T-0257 (fuzz corpus + greedy games).
- Restart backendu przed ręczną grą (pola `GameState` T-0484/T-0486, routes T-0485).
## Decyzje
- Visual checks T-0494..T-0499: jeden batch po T-0500 sweepie, nie per ticket.
- T-0491: ręcznie rozwinięty chip bez re-collapse timera; przycisk Collapse zamiast timera.
- „Opus free, no /usage question” nadal obowiązuje.
## Otwarte pytania
- Follow-upy dla directora (noty `done` w QUEUE): T-0490 portal TechnologyOverlay/brak focus restore/fallback `awaitingMapPick`; T-0492 overlap 1280px ~124px, slot kluczowany `aria-label`; T-0493 chip ~6px overlap via `useHudMetric`, hand panel może wyjść poza viewport top; T-0502 spectator nadal widzi offers line; T-0487 stale field comments.
- T-0491: czy user chce timera re-collapse po ręcznym rozwinięciu? Blokuje: decyzja usera.
- Lobby T-0469..T-0476 (nadal aktualne, szczegóły w QUEUE): T-0469 `factionOffers` w `GET /lobby` dla każdego seatu ⚠️ ASSUMPTION poufne? + host PATCH bypass; T-0470 lobby log fork zamiast `core.chat.ChatLog`; T-0471 listing tags z globalnych źródeł, UDP responder bez locka, spectator slots bez wygaszania, brak noty R44 dla watch; T-0475/T-0476/T-0481/T-0482 jak w poprzednim ACTIVE.
## Pliki
- docs/handoff/ACTIVE.md
- docs/PROGRESS.md
- docs/tickets/QUEUE.md
- docs/archive/PROGRESS_ARCHIWUM.md
