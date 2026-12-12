## Stan
Sesja nocna domknęła całą close-out wave 1+2; HEAD `c7ed40c6` (= gate regen `75a0b6fa` + PROGRESS commit tuż po). Wszystkie QUEUE Active done poza: T-0294, T-0345, T-0257, T-0343 (review), T-0344 (review). RESTART backendu przed grą ręczną (queued plays T-0353, pause chain, legal enumeration zmieniły się od ostatniego manual runa).
## Zrobione
- Close-out wave 1+2 domknięta. QA w `8833dc34` (commity przed close T-0384 już w środku): full non-engine 10663 passed (`demo_tiles` wyłączone tylko w worktrees — brak gitignorowanych obrazów, w main tree pass), fuzz subset serial green (seeds 1/2/11/125 `first_rejected {}`; `deal_rotation` serialnie pass, xdist crashuje pod loadem), legal_windows 46, ruff+mypy clean (838 plików).
- Gate `docs/audit/GATE.md` zregenerowany (`75a0b6fa`): A GREEN, B untested 96/121 broken 0, C GREEN slips/unreachable 0, D stale z dumpów 2026-12-09 (8 undated/7 stalls; 6 undated/2 stalls) do T-0257, E/F not run.
- T-0343 kod commitnięty `988ae919`, T-0344 kod commitnięty `c980dad0` — oba status review (patrz Otwarte pytania).
## Do zrobienia
- Kolejność następnej sesji: (1) user sprawdza badge „Live” w dev dla T-0343 (~2 min); (2) T-0294 `docs/tickets/T-0294-window-sweep-rerun-and-visual-review.md` — sweep rerun + eye review (orchestrator, CPU alone; najpierw rebuild flows index; Ember first-pass + Opus verify jeśli dostępny); (3) T-0344 step-6 smoke (`PLAYTEST_GAMES=official-4p PLAYTEST_MINUTES=5` wg Result command ticketa) tuż przed/razem z użyciem harnessu; (4) T-0345 agent playtest run; (5) dyrektor ticketuje findingi ze sweepów; (6) T-0257 fuzz corpus + greedy do 10 VP LAST. Powtarzać (2)-(5), aż gate rows A–E + `playtest_agent` = 0.
- Follow-upy dyrektora w prozie `docs/tickets/QUEUE.md`: exploration archetype sweep attribution (17 explores nadal untested w row B mimo testów); `text_vs_code_results` superseded zrobione jako T-0406.
## Decyzje
- Auto-pass przy otwarciu pauzy = odrzucony (user, R54); queued play zewnętrzny = pass (T-0353, director-approved); Sh'val planet-pick sub-case = decyzja usera (R61/C_leaders); StrictMode w dev zostaje ON (decyzja usera; opt-out `VITE_STRICT_MODE=0`).
## Otwarte pytania
- T-0343 (`988ae919`, status review) czeka na 2-minutowy dev check badge'a „Live” przez usera; T-0344 (`c980dad0`, status review) — step-6 smoke nieodpalony, blokuje: odpalić wg Result command przed T-0345.
- Znane todos za `xfail(strict)` (szczegóły: `## Result` każdego ticketa; pełna lista też PROGRESS blok 71): bribery/5 (RepGov nie gate'uje Bribery), quantumcore/2 (WARFARE prereq), dannel/7 (corpus kontra karta), tactical-bombardment/3+5 (corpus vs T-0204), colonial/4, economic/1, minister-of-industry/1 (fix: `is_space_dock` w agendas_pax_2), discretionary/2 (ASN timing), emergency/6 (discard timing reading), wormhole-research/4 (capacity check po zniszczeniu carriera), agenda-phase/1+3 (unable voter nadal w abstained), moll-terminus/6 + valkyrie/3 (Direct Hit vs mech), assault-cannon/6 (galvanized die), fleet-logistics/8 (cargo choice), space-dock-ii/1 (corpus: six, karta: 4/dock), lazax/1 (corpus vs karta), bioplasmosis/2 vs /3, spatial-conduit/1 (likely superseded [A]), t-ro/5 (premise unlimited infantry).
- Opus był wyczerpany do 03:40 2026-12-12: reviewy oznaczone „(Opus reviewer)” w QUEUE robił substitute reviewer — opcjonalny re-review diffów łańcucha T-0353 przez Opusa w świeżej sesji, jeśli user zechce.
## Pliki
docs/handoff/ACTIVE.md
docs/audit/GATE.md
docs/PROGRESS.md
docs/tickets/QUEUE.md
docs/tickets/T-0294-window-sweep-rerun-and-visual-review.md
docs/tickets/T-0316-queued-plays-resolve-in-rule-order.md
docs/tickets/T-0345-agent-playtest-run-and-eye-review.md
