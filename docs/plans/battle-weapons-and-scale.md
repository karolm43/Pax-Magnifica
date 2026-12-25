# Battle: weapons, scale and fighters in pairs

Status: AGREED (user, 2026-12-25). Tickets: T-0945 (sharp sprites), T-0946 (the battle itself), T-0947 (faction ships). Builds on `docs/plans/battle-flight.md` (T-0904)
and replaces parts of its decisions 2, 3 and 5, for fighters only (see "What it replaces").

## Problem

The user, 2026-12-25: "the fighters fly like bees, the rest of the ships is cool"; the scale is a problem, "I wanted it to be felt that some are
bigger"; the lasers should be more modern; "a real fight, as in decent hard sci-fi".

Causes in the code (`main`, `1c0c06be`):

- **Bees.** Every fighter has its own lane, depth and break-away side, chosen by a seed (`aimOf`, `sortie` in `frontend/src/domains/battle/manoeuvres.ts`),
  and turns round in about 1.4 s (`ATTACK.turn`). Between the volleys they peel off one by one (`looseWing`, `patrols.ts`). This was the answer to round 1 of
  T-0904, where a wing "flew like one blob". The way out is in the middle: **pairs**.
- **Scale.** `SHIP_SIZE` (`formationLayout.ts:9`): a dreadnought is 1.35 times a cruiser and 2.8 times a fighter. The white sticker outline of the sprites is
  equally thick on every hull, so a fighter and a dreadnought read as stickers of one set.
- **Sharpness.** The battle draws the 1x sheet (a dreadnought is 77 px). Larger ships would be blurred.
- **Weapons.** Neon beams and glowing blobs, chosen by the number of the die and not by the ship. Missile smoke billows in a vacuum and is drawn over
  the centre column with the dice, against "Interface always wins".

## Decisions

1. **Tone: hard sci-fi with a pinch of fantasy.** Ships and shots behave physically; light may be prettier than physics allows. Visible lasers stay
   (user: "it is sci-fi, so we can have a bit of fantasy, lasers maybe").
2. **Fighters fly in pairs with inertia** (*The Expanse*, *Battlestar Galactica*). A pair burns, cuts the engines, coasts, turns its nose to the target while it
   drifts, fires in passing, and brakes with its thrust. The wingman repeats the leader's move a moment later. Pairs differ from each other in time and
   line, never in style. Between the volleys pairs hold formation beside the ship they cover; a change of place is rare and done by a pair.
3. **Moderate scale** (user: "I do not want to overdo it"). Targets: a dreadnought about 4 times a fighter and about 1.6 times a cruiser; flagship and war sun
   about 1.2-1.3 times a dreadnought. The order of the classes stays. The common scale (`fit`) still shrinks a large fleet as a whole.
4. **No white outline in the battle.** A thin edge of light in the colour of the side takes its place; a dark hull must still stand out from space.
5. **The weapon tells who fires.** Thin sharp lines with a white core, the colour of the side only on the edge.

   | Ship | Weapon |
   |---|---|
   | Fighter | a short burst of tracers |
   | Destroyer | a dense stream of point defence; in the Anti-Fighter Barrage a curtain of it |
   | Cruiser | a torpedo: it leaves cold, lights its drive, burns, goes dark and coasts |
   | Carrier | the same torpedo, lighter |
   | Dreadnought | a railgun: a charge runs along the hull, a thin white line, recoil |
   | Flagship | a thin laser that cuts across the hull and heats it |
   | War sun | a sun lance, see decision 10 |

6. **A miss means something.** Point defence shoots the torpedo down, a slug passes the hull by a hair.
7. **A volley has an order:** railguns and lasers from afar, then torpedoes, then the fighters come in. It may take up to about 1.5 s longer than today
   (`VOLLEY_MS` 5200).
8. **Hits have consequences, but only true ones.** The owner assigns the hits AFTER the volley, so a shot must not promise a loss:
   - the ship that is struck glows, sparks and sheds a little for a moment, then recovers;
   - a lasting wound (glowing hole, venting gas) belongs only to a ship with sustained damage;
   - debris that drifts until the end of the battle comes only from destroyed ships.
9. **Light:** the flash of a big gun lights the hulls beside it for a moment. No flash over the whole screen.
10. **The war sun gets a new weapon** (user, 2026-12-25: "the war sun can be new too, cooler"). It fires last and alone. It draws in light: the hulls and stars
    beside it dim, the glow gathers in its core. Then one heavy white-gold lance burns across the field and moves on from target to target, one for each die.
    A hit leaves the armour melting for a moment, a miss burns past the hull. It is slow and heavy, the strongest thing in the battle. Its entrance stays.
11. **Faction ships keep their idea and get the new style** (T-0947). Ten ships have a shot of their own, made in the old neon style: Strike Wing Alpha, Exile, Linkship, Saturn
    Engine, Corsair, Super Dreadnought, Exotrireme, Prototype War Sun, Advanced Carrier, Hybrid Crystal Fighter. Each is redone as a relative of the weapon of its class: the
    same material and physics, its own idea from the lore. Version II stays visibly stronger than version I.
12. **Flagships share the laser of T-0946.** Only Memoria I and II have a shot of their own (T-0148, accepted by the user), which stays. A weapon for each of the other
    flagships is an idea for later (backlog).

## What it replaces in `battle-flight.md`

For fighters: "change place one by one, each on a curve of its own" (2), "nose along the flight path" (3), "each on its own line ... break away to
different sides" (5). All else stays: bodies with mass, flames only from the thrusters that fire, entrance, war sun, retreat, wrecks, no fake 3D, interface always
wins, nobody fires or turns behind the centre column, everybody home before the viewer picks a ship.

## Implementation and testing decisions

- `Order.nose` (`flightBody.ts`) already separates the bow from the course: the turn while drifting needs no new model.
- The engine decides every result; a plan only dresses it up. A hit lands on its target at the planned time.
- The seam is the pure plan (`patrols.ts`, `manoeuvres.ts`, `formationLayout.ts`) and `shotKind` in `BattleVolley.tsx`. Existing tests are adapted, not dropped.
- Sharp sprites are files made once by the script of T-0945; without them the battle shows today's sprites.

## Out of scope

Ground combat (apart from the sharper sprites), the Tyrant's Lament and the signature shots of T-0148 (they keep their looks), new sound files, unit sprites on the map, combat
rules, dice, layout of the battle window.
