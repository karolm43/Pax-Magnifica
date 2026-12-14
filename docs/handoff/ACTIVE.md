## Stan
Block 82 (orchestrator session, 2026-12-14) closed; HEAD `f9e673a1`; T-0257 night run ON HOLD. Director is planning block 83 in a parallel session; `git status` dirty files (`docs/tickets/QUEUE.md`, T-0562..T-0574, setup frontend) are theirs — do not touch.
## Zrobione
- T-0542 orchestrator loop `5fa86015`.
- T-0559 official lore restored `4e330d8a`.
- T-0560 chronicle epithet comma `c859f1d7`.
- T-0556 Assail vs neutral `13ac659a`.
- T-0561 battle lore withdrawal `38f2e413`.
- T-0557 engine `held_release` not presence + `law_token_spend` parity test `4ea229a0`.
- T-0558 Space Cannon destruction pause (engine legal, panel `paused`, wait reason, Crash Landing) `f9e673a1`.
## Do zrobienia
- Director tickets two replay bugs, fix before T-0257: (1) Tarrock (T-0552 `2d23a8e5`): `src/core/hooks/planets_legendary.py:1302` builds ref `("player", outcome)` but `src/core/offer_inputs.py` REF_KINDS has no `player` -> `ValueError: Unknown option ref kind 'player'` in agenda round (`fuzz_reports/pax/fuzz_agenda_seed60.json`).
- (2) `action_card_play: fields differ ['boosts'] :: boosts.len: 1 != 0` engine-vs-HTTP parity mismatch at step 233 of `fuzz_reports/pax/fuzz_mixed_seed16.json`.
- T-0575 (open): `SpaceCannonStepPanel.tsx` still shows fire/pass while `paused` (T-0558 leftover, user decision).
- T-0257 (night run, 3p + 4p) after both bugs fixed; re-planned in block 83 as a separate night session.
## Decyzje
- T-0257 ON HOLD by user decision until the two bugs above are ticketed by director and fixed.
- Backend restart needed before manual play: new Activity fact `battle_retreat`, battle history `retreated`, Space Cannon panel `paused`.
- Lesson T-0558 (3 attempts): changing a central predicate (`pending_hits()`) flips every caller — brief builders to grep all callers (engine legal, actor wait reasons, API panel, frontend role) up front.
## Otwarte pytania
- None blocking here; director owns block 83 (T-0562..T-0574) planning in the parallel session.
## Pliki
- docs/handoff/ACTIVE.md
