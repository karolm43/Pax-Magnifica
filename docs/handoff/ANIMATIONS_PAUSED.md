# Faction animation block — brief for a NEW orchestrator (2026-12-05)

> PAUSED 2026-12-05 by the user: the PAX expansion goes first. Resume this block only when the user asks.
> The next free ticket id below is stale — count `docs/tickets/T-*.md` instead.

Talk to the user in Polish. Never push. Do not resume the old session; details live in the tickets.
## Stan
UI block T-0041..T-0073 is closed and committed (13 commits, HEAD `29d73e5d`, full check green).
The new block is faction animations, driven by the user's ticks in `docs/ANIMATIONS_PLAN.md`.
## Zrobione
- Full check green: ruff, mypy, pytest 6388, bot runner 16, tsc, eslint, vitest 1640, build, Playwright 12.
- No open tickets; next ticket id is T-0074. Tree clean (only this file untracked).
- T-0064 prepared the engine facts for Devotion, Van Hauge, Vortex, Pillage, Harrow, Quash.
## Update 2026-12-05 (evening) — the user's ticks are in
- `docs/ANIMATIONS_PLAN.md` § "Decisions so far" is the index: 31 `new`, 3 `drop` (The Icon, Sundered,
  Visionaria Select stays removed), rules U1 (faction units) and P1 (ticked without a description = `new`,
  the designer proposes). Every answer is rewritten in English at its line; ambiguities were asked and resolved.
- U1 look = **physical hardware on the hull** (barrels, plates, antennae, pods) as SVG parts over the existing
  sprite, not glow/motion and not new sprite sheets. Proposed and **not yet confirmed**: a pilot on one unit
  (Super Dreadnought II, L1Z1X) before the other seven — ask the user first.
- Sheet fixes: Keleres faction tech is Executive Order under Thunder's Edge (I.I.H.Q. is the breakthrough);
  Executive Order gets no animation. Muaat's Prototype War Sun I is its own unit (`muaat_warsun`).
- Still paused for PAX: the user said "not today". No tickets written for this block yet.

## Do zrobienia
1. Start from § "Decisions so far" in `docs/ANIMATIONS_PLAN.md` (the ticks are done). Group the 31 `new` items
   into tickets; U1 is its own block (8 units × 2 versions), starting with the pilot if the user confirms it.
2. Per chosen item: a `builder` ticket for the engine facts first — confirm the engine sends position, units and the
   victim (only the six from T-0064 are checked). Then `designer` tickets of 3-4 animations, one designer at a time.
3. The redraws already decided (lines marked `🔁 REDRAW`) minus The Icon and Sundered, now `drop`; two need a
   battle-window version (Bastion hero, Mentak hero); Quash needs an agenda-window surface (weakest candidate).
4. The user still has to check in a real game after a server restart: sounds; war sun and ground combat in the battle
   window; flash at the map edge; two players over the network incl. the hand fade (T-0067); bots in a built package;
   the many-dice hitch; the Naaz-Rokha mech (0.6 in `BATTLE_GLYPH_SCALE`) at `/dev/fx`.
5. Not urgent: the longest task in a 25v25 first roll (~178 ms) sits in `HeroBoardFxLayer`,
   `HeaderMenu.checkForOverflow` and the battle window restyle (T-0061 `## Result`).
## Decyzje
- Strength follows the card's effect, never more pieces than the card moves; colours from
  `assets/factions/<faction>.png`; real unit sprites in the player's colour; ships in the battle window keep the fleet
  angle; T-0063 (quiet violet Yin) is the measure for small effects; motifs from lore/cards
  (`docs/ANIMATIONS_LORE.md`), never puns or stock icons.
- Every effect must be visible — a battle window hides the map. The hero always has an animation; besides it only the
  coolest things of a faction.
- Designer costs ~10-15 percentage points of the Claude limit per ticket: before EACH designer start ask the user for the
  percentage and reset time (>=60 % small ticket only, >=80 % none). It may not edit `docs/rules` or
  `docs/ANIMATIONS_LORE.md`; `scribe` pastes its rows.
- `redcreusshero` (Codex 4 "A Tall Stranger") is excluded until the Liberation of Ordian mode exists (T-0072); the
  engine already treats the three Codex 4 Crimson leaders as superseded.
- `explore` has a read-only shell (graphify, git status/diff/log/show); no `rg` on PATH.
## Otwarte pytania
- U1 pilot on Super Dreadnought II first? (proposed 2026-12-05, unanswered)
- Does the engine send position/units/victim for every item outside T-0064's six? ⚠️ ASSUMPTION none verified yet.
## Pliki
`docs/ANIMATIONS_PLAN.md`, `docs/ANIMATIONS_LORE.md`, `docs/tickets/T-0043*`, `docs/tickets/T-0063*`, `docs/tickets/T-0064*`, `docs/tickets/T-0072*`
`frontend/src/domains/game-shell/components/KeyMoments/`, `frontend/src/domains/map/components/layers/`
`frontend/src/shared/ui/SignatureMarks/`, `frontend/src/domains/battle/BattleSignatureFx.tsx`, `frontend/src/pages/DevFxPage.*`
`src/core/hooks/factions/`
