## Stan
Block 78 cz. 1 domknięta (HEAD `1005f899`). Director 2026-12-14: zaplanowany block 79 — T-0503..T-0522 (gate B i D + wszystkie follow-upy bez ticketu), kolejka w `docs/tickets/QUEUE.md` („Block 79 notes”). Tickety niezacommitowane — orchestrator commituje je jako pierwszy krok.
## Zrobione
- `2acfaa6b` plan T-0484..T-0502; T-0484..T-0493, T-0500..T-0502 zacommitowane (szczegóły w poprzednich commitach).
- Director: 20 ticketów T-0503..T-0522 + wiersze w Active Queue, `tests/test_tickets.py` zielony.
## Do zrobienia
- Commit ticketów: `docs/tickets/T-0503..T-0522-*.md`, `docs/tickets/QUEUE.md`, ten plik.
- Designery po jednym: T-0494 -> T-0495 -> T-0496 -> T-0497 -> T-0498 -> T-0499 -> T-0520 -> T-0521.
- Backend serial: T-0503 -> T-0506 -> T-0507 -> T-0508 -> T-0509 -> T-0510 -> T-0511 -> T-0512 -> T-0513.
- Frontend builder: T-0514, T-0516 od razu; T-0517 po T-0494; T-0518 po T-0517; T-0515 po T-0497; T-0519 po T-0512.
- Scribe: T-0505, T-0522 kiedykolwiek.
- CPU sam: T-0504 (powtórka 14 starych dumpów), T-0500 narrowed sweep + batch visual checks, T-0501 smoke; na końcu T-0257.
- Restart backendu przed ręczną grą.
## Decyzje
- 2026-12-14: T-0491 zostaje przycisk Collapse, bez timera (zamknięte).
- 2026-12-14: oferty draw-two tajne per seat do startu, host też nie widzi/nie nadpisuje (T-0505, T-0511).
- 2026-12-14: Raid Formation liczy ostateczne kości AFB po przerzucie Scramble (T-0506; R62.11 i F_argent 2.1 już tak mówią).
- Visual checks T-0494..T-0499: jeden batch po T-0500 sweepie.
- „Opus free, no /usage question” nadal obowiązuje.
## Otwarte pytania
- Brak. Po T-0504 director tickety dla dumpów, które nadal padają.
## Pliki
- docs/handoff/ACTIVE.md
- docs/tickets/QUEUE.md
- docs/tickets/T-0503..T-0522-*.md
