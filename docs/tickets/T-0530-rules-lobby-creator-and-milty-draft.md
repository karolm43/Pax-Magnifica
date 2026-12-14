---
id: T-0530
title: Rules - lobby creator, lobby types (Random / Milty) and the Milty draft with slice generation
status: done
owner: scribe
scope: rules
created: 2026-12-14
---

## Goal

Before any code, the lobby creator, the two lobby types and the full Milty draft (slice shape, slice generation and
value, host preview, bans, snake draft, bots, game start) are written down in `docs/rules/R44.md` with their sources,
so T-0531..T-0537 implement one agreed text instead of guessing.

## Context

- Milty is not an official TI4 rule. There is nothing on it in `docs/rules_tirules/` (grep `milty` - no hit). The
  sources are: (a) user decisions 2026-12-14 (this block, listed below); (b) TI4 Lab, `https://tidraft.com/draft/prechoice`
  ("Milty" draft style, "Milty slice settings" window, draft builder) and its public code
  `https://github.com/heisenbugged/ti4-lab` (`src/draft/sliceSettings.ts`, `src/draft/milty/*`, `src/stats.ts`,
  `src/data/miltyTileTiers.ts`); (c) the Milty FAQ at `https://milty.shenanigans.be/` (what a slice is, the snake
  order, optimal value). Cite them in the section header like other user-decision sections.
- The repo has no licence file for TI4 Lab, so the rules text describes the algorithm in our own words; code is
  written from our text, never pasted.
- Lobby sections today: `docs/rules/R44.md:134-157` (44.5a lobby + saves), `:158-184` (44.5b menu, browser, discovery).
  Add two new subsections right after 44.5b: **44.5c Lobby creator and lobby types** and **44.5d Milty draft**.
  Update the 44.5a bullet "Play ... opens a fresh lobby: the 'Players & map' step is the lobby - host sets map, player
  count, bots" so it points to 44.5c (settings now live in the creator).
- Map positions (fact, from code): ring 1 = `101..106`, ring 2 = `201..212`, ring 3 = `301..318`, numbered clockwise
  from the top (`src/core/positions.py:78-87`); 6-player homes `301, 304, 307, 310, 313, 316`
  (`src/core/home_slots.py:18-25`), clockwise from the top.

User decisions 2026-12-14 (verbatim intent, all final):
1. Play -> lobby **creator** first. The creator holds every game setting (VP, PAX / sources, player count, undo,
   clock, map, faction mode, Milty settings). The lobby itself only does seats, factions, colours (Random) or the
   draft (Milty).
2. Lobby types: **Random** and **Milty** (Milty EQ, Nucleus, Twilight's Fall, Texas: not now; a "bots" lobby type:
   later, not now).
3. Random: factions either random or chosen by the players; map from a map string or random.
4. Milty: options from TI4 Lab, but only **faction count**, **slice count**, **faction ban phase** and the
   **slice settings window**. No separate speaker order, no faction bags, no colour draft, no minor factions.
5. Milty is **6 players only**.
6. Host sees the generated slices and factions first (nobody else), can reroll, and accepts; only then the lobby
   opens and everyone sees slices, factions and the map.
7. Players join over time. The draft starts when **all 6 seats are filled** (humans or bots) and the **host clicks
   Start draft**. The snake order is drawn at that moment.
8. Bans: the pool shown in the preview is `faction count + 6`; after Start draft each player in draft order bans one
   faction from that pool; exactly `faction count` stay for the draft.
9. Defaults: 9 factions, 7 slices. Faction count 6..max available; slice count 6..max the tiles allow.
10. A bot seat in Milty picks (and bans) a **random legal** option.
11. Milty tiers are a community standard (miltydraft.com via TI4 Lab), not an FFG rule; the slice settings window has
    a "Use Milty tiers" switch (default on). Off = any 3 blue + 2 red tiles per slice, balanced only by the value
    range and the minimum R / I limits.
12. The host may reopen the creator from the lobby and change only the settings that do not change what is already
    on the table (see 44.5c "Editable after opening").

## Steps

1. `docs/rules/R44.md` - new **44.5c Lobby creator and lobby types** (sources: user decisions 2026-12-14):
   - Play -> "Create lobby" opens the creator: lobby name, listed / invite-only, lobby type (Random | Milty), then
     the settings: points to win, PAX / expansions + Shard copies, player count (Random 2-6, Milty fixed 6), undo
     policy, clock, and per type: Random = faction mode (Random factions | Players choose, with the existing
     faction pool and "draw two" house options of R28) + map (Map string - empty means the standard map | Random
     map, 6 players only as today) + first speaker; Milty = faction count, slice count, faction bans on/off, slice
     settings window (44.5d), faction pool restriction (R28 pool option).
   - Random: "Open lobby" opens it. Milty: "Generate draft" shows the host preview (44.5d), "Open lobby" after
     accepting.
   - **Fixed when the lobby opens:** lobby type, player count, PAX / sources and Shard copies, faction mode, faction
     pool, draw two, every Milty setting and the accepted slices and factions.
   - **Editable after opening (host, from "Game settings" in the lobby, until the game starts):** points to win,
     undo policy, clock; Random only: map and first speaker. Fixed fields show as disabled with the reason.
   - The lobby shows: seats (human / bot, name, colour, home position), the faction board (Random) or the draft
     tabs (Milty), the map, chat, and a read-only summary of the settings.
2. `docs/rules/R44.md` - new **44.5d Milty draft** (sources: user decisions 2026-12-14 + TI4 Lab + Milty FAQ):
   - **Slice shape (6 players).** A slice is five systems around one home, in this slot order:
     0 = ring-2 system adjacent to the home on the line to Mecatol Rex ("centre tile"),
     1 = ring-1 system on that line,
     2 = ring-3 neighbour of the home clockwise,
     3 = ring-3 neighbour of the home counter-clockwise,
     4 = the ring-2 system equidistant to this home and the next home clockwise (the player on your left)
     ("equidistant"). Example for home `301`: `[201, 101, 302, 318, 202]`. The six slices cover the 30 non-home
     positions of rings 1-3 exactly once. Slots 0 and 1 are the "path to Mecatol"; slots 0, 2 and 3 are "adjacent
     to home".
   - **Tile pool.** Blue and red systems of the active sources, without Mecatol Rex, Fracture and home systems.
     Every blue tile has a tier - high, medium or low - from the Milty tier list (TI4 Lab `miltyTileTiers.ts`, which
     takes it from miltydraft.com); red tiles form the red tier. Each slice gets one high, one medium, one low and
     two red tiles. Max slice count = min(high, medium, low, red / 2) for the active pool (11 with today's sources).
   - **"Use Milty tiers" switch** (slice settings window, default on; user decision 2026-12-14). Off: tiers are
     ignored - each slice gets any three blue tiles and two red tiles, and balance comes only from the value range,
     the minimum optimal R / I and the other limits. Max slice count then = min(blue / 3, red / 2) (11 today).
   - **Optimal value of a planet:** the higher of resources and influence counts, the other counts 0; a planet with
     equal resources and influence counts that value as "flex" (F). Slice optimal = sums R, I, F over its planets.
   - **Slice value** = for each system: optimal R + I + F, +0.5 per technology specialty, + legendary bonus
     (Hope's End +2, Emelpar +3, Industrex +2, any other legendary planet +1), +1 per trade station (planet type
     space station), +2 if the system is an entropic scar; on the path to Mecatol (slots 0-1) a supernova -2 and a
     nebula -1; the equidistant system (slot 4) counts x0.5. All these numbers are host settings with these
     defaults.
   - **Slice settings window** (host, in the creator; defaults = "Reset to Milty defaults"): use Milty tiers (on);
     slice value range 9-13;
     minimum optimal resources 3 and influence 4 per slice, counted as R + F and I + F (a limit below 1 is off);
     alpha wormholes at least 2, beta wormholes at least 2 (whole draft); legendary planets between 1 and 3 (whole
     draft); slice quality counts (how many slices must have it, default 0 each): safe path to Mecatol (no anomaly in
     slots 0-1), high-quality adjacent (a high-tier tile in slot 0, 2 or 3), safe centre tile (slot 0 has a planet and
     no anomaly); the value modifiers above. Save / Cancel / Reset.
   - **Generation:** draw tiles per tier; the whole draft must meet the wormhole and legendary limits; each slice has
     at most one alpha, one beta and one legendary; tiles inside a slice are placed so no two anomalies are adjacent
     when possible; the quality counts are met by swapping tiles inside slices (an anomaly off the path, a high-tier
     tile next to home, a planet system to the centre); every slice meets the minimum optimal R and I and the value
     range. If no valid set comes out after a bounded number of tries, the host gets "No valid slices with these
     settings - loosen the limits" and nothing changes.
   - **Factions:** `faction count` (+6 with bans) drawn from the playable factions of the active sources (optionally
     limited by the host's faction pool), one per faction family, the same family / mentor rules as the draw-two
     deal (R28).
   - **Host preview (only the host sees it):** slices with their tiles, value, optimal R / I / F and features
     (wormholes, legendary, tech specialties, anomalies), and the faction pool. Actions: reroll all slices, reroll one
     slice (from the unused tiles; the whole draft must still meet the limits), reroll factions, accept. Accept opens
     the lobby; slices and factions are then fixed.
   - **Lobby before the draft:** everyone sees slices, factions and the map; seats fill as people join; the host may
     set seats to bots. "Start draft" (host) is enabled only when all 6 seats are filled.
   - **Start draft:** the draft order is a random permutation of the 6 seats. With bans: each seat in that order bans
     one faction from the pool (banned factions leave the pool). Then the snake: order, reversed order, order again
     (18 picks). In each pick the seat takes one thing it does not have yet: a slice, a faction or a position 1-6.
   - **Position:** position 1 is the speaker; positions go clockwise; position p sits at home `301, 304, 307, 310,
     313, 316` in that order (p = 1 -> 301). The seat's slice is laid around its home.
   - **Who picks:** the seat's player; the host may pick for any seat (for an absent player); a bot seat bans and picks
     a random legal option at once. A player who leaves keeps the seat's picks; whoever takes the seat continues.
   - **Draft complete:** every seat has a slice, faction and position. The map is assembled (homes stay empty slots
     filled by the factions at setup), the speaker is the holder of position 1, then the host starts the game as
     usual (colours are still chosen per seat).
3. `docs/rules/R44.md` - in 44.5a, change the "Lobby = live graphical wizard" bullet to say the settings moved to the
   creator (44.5c); keep the rest.

## Done when

- `docs/rules/R44.md` has 44.5c and 44.5d with the source line, every number above, the slot order with the `301`
  example, and the fixed / editable lists; 44.5a points to 44.5c.
- No `⚠️ ASSUMPTION` left in the new text (every point above is a user decision or a cited TI4 Lab / Milty FAQ fact).
- Guard: `tests/test_tickets.py` green.

## QA

```bash
uv run pytest -q tests/test_tickets.py
uv run python -m src.audit
```

## Out of scope

- Any code, tests or `assets/` change (T-0531..T-0537).
- `docs/rules/R28.md` faction-pool / draw-two text (unchanged; 44.5c only refers to it).
- Milty EQ, Nucleus, minor factions, other player counts, a bots lobby type.

## Result

Done (2026-12-14): `docs/rules/R44.md` gained 44.5c (lobby creator and lobby types, with the fixed / editable
lists) and 44.5d (Milty draft: slice shape with the `301` example `[201, 101, 302, 318, 202]`, tile pool and
tiers, optimal and slice value, slice settings window, generation, host preview, bans and snake draft), each
with its source line; the 44.5a lobby bullet now points to 44.5c. No `⚠️ ASSUMPTION` in the new text.
QA: `uv run pytest -q tests/test_tickets.py` (6 passed) and `uv run python -m src.audit` (OK) — both re-run
after the ticket update below. No code, tests or other docs touched.
