## Stan
2026-12-20 block committed: T-0767..T-0820 incl. T-0780/81/82, T-0813..T-0820, T-0748 (visual suite; user approved 91-window contact sheet; baselines/saves local-only) and T-0749 (gate row E). Nothing of ours uncommitted; `docs/LORE_STYLE.md` is modified by a parallel session. Backend restart needed before play.
## Zrobione
- Agenda, bot locks, combat, production, objectives, activity and cleanup per last `docs/PROGRESS.md` block and `git log --oneline 4a1f692a^..HEAD`.
- T-0748 `npm run e2e:visual` (91 fixtures) and T-0749 gate row E; row E is RED only because of the pre-existing 1920x1080 `/dev/slots?activity=1` turn-actions-covers-hand-dock failure.
## Do zrobienia
1. User decision pending: open a designer ticket for the pre-existing 1920x1080 `/dev/slots?activity=1` turn-actions-covers-hand-dock failure — do not open unasked.
2. T-0257 night run on the orchestrator: CPU alone, nothing else running; plan in its ticket.
3. Restart backend before manual play; leave `docs/LORE_STYLE.md` alone.
## Decyzje
- T-0748 baselines and fixture saves stay local-only.
- Gate row E = T-0741 + T-0748 summaries; missing/malformed/undated = red with named offenders.
- CPU-heavy runs never alongside e2e; no two e2e at once.
## Otwarte pytania
- Designer ticket for the pre-existing 1920x1080 `/dev/slots?activity=1` turn-actions-covers-hand-dock failure? Blocks row E from green.
- Unticketed ideas: Senate `voterSeats` ignores Executive Order trade goods; `actionCardPool` / `deckPiles.entriesFromIds` multi-copy lore gap.
- T-0785: user still to judge the tall/narrow combat hover card in a live game.
## Pliki
docs/PROGRESS.md
docs/tickets/ (T-0748, T-0749, T-0767..T-0820)
docs/tickets/QUEUE.md
docs/handoff/ACTIVE.md
docs/LORE_STYLE.md (uncommitted; parallel session, not ours)
