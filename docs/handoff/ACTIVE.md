## Stan
HEAD `97c9f80d`. Bloki 73-74 domknięte: T-0420..T-0445 scommitowane, drzewo czyste. Gate rows B `0b220a45`: untested 96->8 official, 121->13 PAX, broken 0. Backend zmieniony (T-0421, T-0422, T-0439, T-0441) — restart serwera przed ręczną grą.

## Zrobione
- Fale okien T-0433..T-0444: jeden banner top slot, okna nigdy nie nakładają się ani nie zakrywają top baru, footery battle, przycięte panele (Harrow, Space Cannon, agenda), pełne nazwy, `--z-grant-window` (T-0440), jeden primary w ESTABLISH (T-0439).
- Flow coverage T-0428..T-0432: scenariusze API dla action cards, tech/unit upgrades, agend, planet, relic i TE w obu setach.
- Sweep T-0443 (`frontend/e2e/audit/windows.audit.ts`): checks banner-top-slot / stacked / no-clipped-button; harness T-0445 wychodzi z setup screena i loguje nieudane requesty (smoke 126 shots, brak zamrożonych klatek).

## Do zrobienia
- T-0294: re-run sweep + eye review (checks T-0443 powinny być green po T-0434/T-0435). Visual checks odroczone przez T-0436/37/38/40/44; sweep nie ma stanu planszy z dużą liczbą żetonów.
- T-0345: playtest — NAJPIERW wyczyść `fuzz_reports/playtest/<game>/` (986 starych sidecarów zostało w official-4p); harness z T-0445 działa.
- T-0257 LAST, po T-0294 i T-0345. Każdy run sam na CPU.

## Decyzje
- Routing: Muse Ember na limicie -> fallback builder = SubQ Savant (`opencode/subq-savant-1.4-free#high`); bezpośredni `deepseek/...` bez salda; `opencode-go/deepseek-v4.1-flash#high` działa.
- Edycje biletów/QUEUE tylko przez Python, `encoding="utf-8"`, bez BOM — PowerShell 5 `Set-Content` dodaje BOM i psuje `tests/test_tickets.py`.

## Otwarte pytania
- Follow-upy dyrektora w `docs/tickets/QUEUE.md`: per-set `@covers`; flake hacan xdist od `136a982c`/T-0381; PromptDock poza stosem floating; Trade table 632 px; wspólna pozycja pilla; bluff-probe 81x 422 `/bot/reaction-pause/release`; superseded `md_c1`/`x89` w sweepie.
- Custodia Vigilia nieosiągalna (strict xfail, T-0431); oficjalny Assail +1 bez faktu w Activity. Właściciel: dyrektor.

## Pliki
- docs/handoff/ACTIVE.md, docs/PROGRESS.md, docs/tickets/QUEUE.md + T-0420..T-0445-*.md
- docs/audit/GATE.md, frontend/e2e/audit/{windows.audit.ts,playtest.playtest.ts}, scripts/playtest_sheets.py
- frontend/src/{domains,styles} (fale T-0434..T-0444), src/core/faction_components.py, src/api/web_game.py
