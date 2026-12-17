## Stan
Block LORE-1 (card lore in the official voice) is paused at the USER CHECKPOINT after T-0688. Orchestrator session 2026-12-17; next block starts fresh from this file + `docs/tickets/QUEUE.md`. Tree clean at aee3fa56.
## Zrobione
- T-0686 provenance script `scripts/lore_provenance.py` + `tests/test_lore_provenance.py` (770915ce).
- T-0687 `docs/LORE_STYLE.md` (ebc61926): two Opus reviews + user review (tonal registers, signed-quote form, punctuation); humanizer skill Lore Mode (git-ignored) now defers to it.
- T-0688 DS leader lore rewritten: `dsCardLore.ts` leader map, `dsFactionLore.ts` Bayari->Bayan (aee3fa56); attempt 3 fixed last 3 blind-test flags + tics; audit `docs/audit/2026-12-17/lore/T-0688.md`. Attempt-2 text was swept into the parallel session's commit 04830ef6.
## Do zrobienia
- FIRST (user note 2026-12-17): DS leader lore opens on the leader's name far more often than the printed cards. Measured on the leader maps: official 15/90 open on the name and 35/90 on a quote; ours 51/103 on the name and 12/103 on a quote. Scribe adds an "Openings" passage to `docs/LORE_STYLE.md` §2 (observation and examples, no quota): printed leader cards mostly open on speech or on a scene, and the leader enters later or by title. Then a short builder rework of the T-0688 `leader` map breaks up the "Name verb-ed..." openers, followed by a blind round. Apply the same check to T-0689..T-0695.
- Show user the T-0688 checkpoint (10 entries from `docs/audit/2026-12-17/lore/T-0688.md`) if not confirmed; scribe puts their notes into `docs/LORE_STYLE.md`.
- Then in parallel (disjoint files): DS lane T-0689 -> T-0690 (`dsCardLore.ts`); cardLore lane T-0691 -> T-0692 -> T-0693 -> T-0694 -> T-0695 (`cardLore.ts`, after both lanes). Block end: scribe PROGRESS.md entry for LORE-1.
## Decyzje
- Lore need not state the card effect, may hint; variety across neighbours is the aim. Names follow `dsFactionLore.ts` when they differ: Bayan, Krill Drakkon, Kenn Tucc, Typp Half-Ear (user 2026-12-17).
- T-0691 = Uncharted Space d100-d123 + new lore for the 37 DS tiles d01-d36 (home systems + anomalies) + PAX relics without lore (bsp_metalivoidarmaments, bsp_metalivoidshielding, bsp_thesilverflame) + Absol relic texts; DS/US relics not in pax.json are skipped.
- Writers `builder`/`claude-agent/opus#medium`; lore reviewer `reviewer`/`claude-agent/opus#high`. Blind test: orchestrator builds 20 ours + 10 official same-kind entries via seeded shuffle (inline python via shell), keeps key; reviewer reads only `docs/LORE_STYLE.md` + list.
- Orchestrator/scribe cannot edit `.agents/**`. Always `git status` + log before commit: a parallel session sweeps files.
## Otwarte pytania
- T-0686 nit: `--component-class` CLI option untested.
## Pliki
- docs/handoff/ACTIVE.md (this file; not committed), docs/tickets/QUEUE.md, docs/LORE_STYLE.md
- scripts/lore_provenance.py, tests/test_lore_provenance.py
- frontend/src/entities/lore/dsCardLore.ts, frontend/src/entities/lore/dsFactionLore.ts, docs/audit/2026-12-17/lore/T-0688.md
