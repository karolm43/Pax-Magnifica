## Stan
Block 81 zamknięty w tej sesji orchestratora (2026-12-14); tickety T-0530..T-0541, T-0549..T-0555, T-0598..T-0601 committed; HEAD = commit PROGRESS zaraz po tym briefie.
Release: `release\PaxMagnifica-2026-12-14\PaxMagnifica.exe` + `release\PaxMagnifica-2026-12-14.zip` (1.36 GB), z working tree incl. niecommitnięte portrety usera.
## Zrobione
- Lobby creator + Milty draft + slice generation (T-0530..T-0537): `src/core/milty_slices.py`, `src/core/milty_draft.py`, `src/api/routers/lobby_milty.py`, `frontend/src/domains/setup/**`.
- PAX Discordant Stars tiles d100-d123 + legendaries Silence/Echo/Domna/Prism/Tarrock (T-0549..T-0552): `docs/rules/R67.md`, `docs/rules/R60.md`, `src/core/hooks/planets_legendary.py`.
- Lore pass + check (T-0553..T-0555): `frontend/src/entities/lore/cardLore.ts` (+ six lore files), `docs/audit/2026-12-14/LORE_REVIEW.md`.
- Main menu / faction preview / lobby board (T-0538..T-0541, T-0598, T-0600, T-0601): `frontend/src/pages/home/Transmission.tsx`, `frontend/src/domains/setup/preview/**`.
- Milty creator prepares first (T-0599): `src/api/routers/lobby_milty.py`, `frontend/src/domains/setup/creator/**`.
- PROGRESS Block 81: `docs/PROGRESS.md:606`.
## Do zrobienia
- Director: ticket wyboru technologii startowej w grze (nie w lobby draft; Milty dziś defaultuje) — `docs/tickets/QUEUE.md`.
- Block 82 (T-0556..T-0561, T-0257) i T-0562..T-0597: równoległa sesja orchestratora — nie ruszać.
- T-0542 (orchestrator loop file): druga sesja / user.
## Decyzje
- User 2026-12-14: Milty = 6 graczy; technologia startowa w grze; DS tiles tylko PAX, d105 low; legendaries wg R60 60.7; official lore nietknięte.
- T-0601 main-menu block przerobiony na Opus Medium (user odrzucił wynik Embera) — visual showpieces na Opus, gdy user prosi.
- Restart backendu przed grą: Milty routes, lobby draft fields, DS tiles, `tarrock_predictions`; stare save'y działają.
## Otwarte pytania
- Portrety usera `frontend/public/faction_portraits/*.png` (+ nowe `axis.png`, `celdauri.png`) niecommitnięte — commit decyduje user.
- Szerokość menu block przy 1280 px (węższy blok?); przywrócenie official near-official lore (T-0559 w bloku 82).
- Follow-upy: nazwy zdolności DS w Activity feed; koszt oferty Domny na dużych mapach.
## Pliki
- docs/handoff/ACTIVE.md
- docs/PROGRESS.md
