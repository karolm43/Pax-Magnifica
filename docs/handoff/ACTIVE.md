## Stan
2026-12-21 orchestrator block: UI sound pipeline (/dev/sounds) and hand-dock / turn-panel layout work done and committed; release zip built but exe not smoke-tested. Working tree clean; no active ticket.

## Zrobione
- T-0845..T-0853, T-0855: synth UI sounds, /dev/sounds page (all sounds playable, live recipe sliders, copy recipe), shipped sample playback with synth fallback + DEV audition override, CC0 candidate packs (scripts/ui_sounds.py fetch/prepare, manifest), Candidates section in /dev/sounds; battle/map Play audible (T-0855).
- T-0847, T-0848, T-0849 (9941a84c, strategy cards + turn panel to left column, chat joins Decisions on right), T-0850, T-0856 (c6fbe864, Techs tab back to pre-T-0848 tile look at 110%).
- T-0854 (00a95d67): deferred — user rejected all current Kenney UI sound candidates; synth sounds stay; /dev/sounds Candidates section is ready for new packs.
- Release: release/PaxMagnifica/PaxMagnifica.exe and release/PaxMagnifica-20261221.zip (2.70 GB) built; exe NOT smoke-tested.

## Do zrobienia
1. Smoke-test release/PaxMagnifica/PaxMagnifica.exe before giving it to the user for playtest.
2. Start the next block in a fresh session from this file; no ticket is in progress.
3. If UI sounds resume: add new candidate packs via scripts/ui_sounds.py (fetch/prepare) and audition in /dev/sounds Candidates.
4. Online beta queue T-0831..T-0844: user said do not pursue unless they ask for fixes.

## Decyzje
- Synth UI sounds stay for now; Kenney candidates rejected by user (T-0854 deferred).
- Online beta block T-0831..T-0844 parked unless user requests fixes.
- Techs tab keeps the old tile look at 110% (T-0856).

## Otwarte pytania
- Does the built exe actually run (smoke test pending)? — blocks handing it to the user; any new CC0 sound pack to try is also blocked on user choice.

## Pliki
docs/tickets/QUEUE.md
docs/PROGRESS.md
docs/handoff/ACTIVE.md
scripts/ui_sounds.py
release/PaxMagnifica/PaxMagnifica.exe
release/PaxMagnifica-20261221.zip
