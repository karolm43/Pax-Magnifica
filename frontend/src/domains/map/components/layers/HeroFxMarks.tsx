/**
 * Znaczniki bohaterów w systemach (RULES.md 64.4) — każdy bohater ma własny rysunek pasujący
 * do frakcji (przepisy: `HERO_BOARD_FX`). Rysunki w układzie środka systemu; czas i kolor
 * z CSS (`--tone`, `--fx-ms`, `--d` = opóźnienie kolejnego systemu). Supernowa Muaat ma własny
 * komponent (`NovaMark` w `HeroBoardFxLayer`).
 */
import type { CSSProperties, ReactNode } from "react";
import type { Tile } from "@/entities/game/types";
import { HEX_PATH, TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import { getPlanetPositionsBySystemId } from "@/entities/lookup/planets";
import type { ENCORE_BOARD_FX, FxMark } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import type { SignatureUnits } from "@/domains/game-shell/components/KeyMoments/keyMoments";
import { asyncOfBase } from "@/domains/movement/routeTypes";
import base from "./HeroBoardFxLayer.module.css";
import fx from "./HeroFxMarks.module.css";
import { YIN_COLORS, YIN_CORE, YIN_EGG, YIN_EGG_HALVES } from "@/shared/ui/SignatureMarks/yinEgg";
import { POD, podSpots } from "./yinPodSpot";
import { LEGION_MAX, LEGION_RANKS, SHADOW, legionSpots, type LegionShadow } from "./legionSpots";
import { glassRim, type RimPiece } from "./saarGlassRim";
import { WarSunNova } from "./Pws2SupernovaMarks";
import {
  MAP_GLYPH_SCALE,
  Piece,
  SIGNATURE_GLYPHS,
  SignatureGlyph,
  type SignatureGlyphName,
  type SignatureOwner,
} from "@/shared/ui/SignatureMarks/SignatureMarks";

/** Stałe pseudolosowe (bez `Math.random` w renderze — ten sam wygląd u wszystkich graczy). */
const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));
const vars = (v: Record<string, string | number>) => v as CSSProperties;

export const center = (t: Tile) => ({
  x: t.properties.x + TILE_WIDTH / 2,
  y: t.properties.y + TILE_HEIGHT / 2,
});

/**
 * Map point where a system's mark belongs (RULES.md 64.5): the centre of the PLANET the effect
 * happens on, or the system centre when the effect names no planet (or the planet has no
 * printed position). Public board geometry only - the same for every player.
 */
export function markPoint(t: Tile, planet?: string): { x: number; y: number } {
  if (planet === "avernus") {
    const token = Object.values(t.entityPlacements ?? {}).find((e) => e.entityType === "token" && e.entityId === planet);
    // Same local centre as the Avernus hit disc in PlanetCirclesLayer.
    if (token) return { x: t.properties.x + token.x + 10, y: t.properties.y + token.y - 10 };
  }
  const local = planet ? getPlanetPositionsBySystemId(t.systemId)[planet] : undefined;
  return local
    ? { x: t.properties.x + local.x, y: t.properties.y + local.y }
    : center(t);
}

/** Most marks one system draws at once (a signature may name several planets: Awaken, Mitosis). */
export const MAX_MARKS_PER_SYSTEM = 4;

/** The planets of `tile` a run names, in the run's order, at most `MAX_MARKS_PER_SYSTEM`. */
export function tilePlanets(planets: string[] | undefined, tile: Tile): string[] {
  return (planets ?? []).filter((planet) => planet in tile.planets).slice(0, MAX_MARKS_PER_SYSTEM);
}

/** Where a board flash spreads from (RULES.md 64.5): the first target's planet, else its system. */
export function flashPoint(tile: Tile, planets?: string[]): { x: number; y: number } {
  return markPoint(tile, tilePlanets(planets, tile)[0]);
}

/** Heks o promieniu `r` (płaski u góry jak kafle), wokół (0, 0). */
const hex = (r: number) =>
  `${seq(6, (i) => {
    const a = (Math.PI / 3) * i;
    return `${i ? "L" : "M"} ${(r * Math.cos(a)).toFixed(1)} ${(r * Math.sin(a)).toFixed(1)}`;
  }).join(" ")} Z`;

/** Kilka kopii elementu obróconych równo wokół środka (`--i`, `--n` dla CSS). */
function Ring({ n, offset = 0, children }: { n: number; offset?: number; children: (i: number) => ReactNode }) {
  return (
    <>
      {seq(n, (i) => (
        <g key={i} transform={`rotate(${offset + (i * 360) / n})`} style={vars({ "--i": i, "--n": n })}>
          {children(i)}
        </g>
      ))}
    </>
  );
}

// --- Rysunki -------------------------------------------------------------------------------

/** Arborec — Overgrowth: pnącza z liśćmi i unoszące się zarodniki. */
function Bloom() {
  return (
    <>
      <Ring n={8} offset={12}>
        {() => (
          <g className={fx.vineArm}>
            <path className={fx.vine} d="M 0 0 C 18 -30 -12 -60 8 -96" pathLength={100} />
            <ellipse className={fx.leaf} cx={8} cy={-96} rx={9} ry={4} />
          </g>
        )}
      </Ring>
      {SPORES.map((s, i) => (
        <circle key={i} className={fx.spore} cx={s.x} cy={s.y} r={s.r} style={vars({ "--i": i })} />
      ))}
    </>
  );
}
const SPORES = seq(14, (i) => ({ x: ((i * 61) % 180) - 90, y: ((i * 37) % 120) - 40, r: 2 + (i % 3) }));

/** Sol — Twilight Directive: słup światła, którym żeton dowodzenia wraca w niebo. */
function Beam() {
  return (
    <>
      <rect className={base.beam} x={-26} y={-900} width={52} height={900} />
      <rect className={fx.beamCore} x={-6} y={-900} width={12} height={900} />
      <ellipse className={fx.beamFoot} rx={90} ry={26} />
      <g className={fx.lift}>
        <path className={fx.liftToken} d={hex(36)} />
        <circle className={fx.liftCore} r={12} />
      </g>
    </>
  );
}

/** Hacan — Sanction of the Quieron: szlaki handlowe zbiegają się do systemu, karawany niosą
 * towar, potem deszcz trade goods i wielka moneta Quieron obraca się nad produkcją. */
function Coins() {
  return (
    <>
      <Ring n={6} offset={15}>
        {(i) => (
          <>
            <path className={fx.route} d={`M 0 -440 Q ${i % 2 ? 90 : -90} -220 0 -40`} pathLength={100} />
            {seq(3, (j) => (
              <circle
                key={j}
                className={fx.caravan}
                r={6}
                style={vars({ "--j": j, "--sx": `${i % 2 ? 40 : -40}px` })}
              />
            ))}
          </>
        )}
      </Ring>
      {seq(12, (i) => (
        <g key={i} style={vars({ "--i": i })}>
          <circle className={base.coin} r={9} />
        </g>
      ))}
      <g className={fx.bigCoin}>
        <circle className={fx.bigCoinFace} r={46} />
        <circle className={fx.bigCoinRim} r={36} />
        <path className={fx.bigCoinMark} d="M -14 -16 L 0 -24 L 14 -16 L 14 6 L 0 22 L -14 6 Z" />
      </g>
    </>
  );
}

/** Sardakk N'orr — Brood Swarm: rój N'orr nurkuje ze skrzydłami w szyku, uderza w planety,
 * a trzy cięcia szponów zostawiają żarzącą się ranę. */
function Slash() {
  return (
    <>
      {SWARM.map((b, i) => (
        <g key={i} transform={`translate(${b.x} ${b.y})`} style={vars({ "--i": i })}>
          <g className={fx.bug}>
            <path className={fx.bugWing} d="M 0 0 L -16 -10 L -6 4 Z M 0 0 L 16 -10 L 6 4 Z" />
            <ellipse className={fx.bugBody} rx={4} ry={10} />
          </g>
          <circle className={fx.bugHit} r={14} />
        </g>
      ))}
      {seq(3, (i) => (
        <g key={i} className={fx.clawRow} style={vars({ "--i": i })}>
          <path className={fx.gash} d="M -70 -60 Q -10 -10 60 70" />
          <path className={base.claw} d="M -70 -60 Q -10 -10 60 70" pathLength={100} />
        </g>
      ))}
    </>
  );
}
const SWARM = seq(14, (i) => ({ x: ((i * 67) % 200) - 100, y: ((i * 43) % 150) - 75 }));

/** Winnu — Sins of the Father: korona imperium stempluje Mecatol Rex, promienie dawnej władzy
 * rozchodzą się przez całą galaktykę. */
function Crown() {
  return (
    <>
      <g className={fx.rays}>
        <Ring n={12}>{() => <rect className={fx.ray} x={-10} y={-1500} width={20} height={1400} />}</Ring>
      </g>
      {seq(3, (i) => (
        <g key={i} style={vars({ "--i": i })}>
          <circle className={base.sealRing} r={120} />
          <circle className={base.sealInner} r={86} />
        </g>
      ))}
      <g className={fx.laurel}>
        <Ring n={18}>{() => <ellipse className={fx.leafGold} cx={0} cy={-102} rx={5} ry={12} transform="rotate(30 0 -102)" />}</Ring>
      </g>
      <path
        className={fx.crown}
        d="M -46 22 L -52 -26 L -26 -4 L 0 -40 L 26 -4 L 52 -26 L 46 22 Z M -46 30 L 46 30 L 46 42 L -46 42 Z"
      />
    </>
  );
}

/** Naaz-Rokha — Perfect Synthesis: Forge Legend. Pierścienie runiczne obracają się i zgrywają,
 * z kuźni tryskają iskry, wznosi się kryształ reliktu, a dwie karty strategii rozkładają się na boki. */
function Forge() {
  return (
    <>
      {[118, 92, 66].map((r, i) => (
        <circle key={i} className={fx.rune} r={r} style={vars({ "--i": i })} />
      ))}
      {seq(18, (i) => (
        <g key={i} transform={`rotate(${-70 + ((i * 37) % 140)})`}>
          <circle
            className={fx.ember}
            r={2 + (i % 3)}
            style={vars({ "--i": i, "--dist": `${-120 - ((i * 41) % 110)}px` })}
          />
        </g>
      ))}
      {[-1, 1].map((side) => (
        <g key={side} className={fx.cardOut} style={vars({ "--side": side })}>
          <rect className={fx.scCard} x={-18} y={-28} width={36} height={56} rx={4} />
          <path className={fx.scMark} d="M -8 0 L 0 -12 L 8 0 L 0 12 Z" />
        </g>
      ))}
      <g className={fx.relicRise}>
        <path className={fx.relic} d="M 0 -58 L 26 -16 L 14 40 L -14 40 L -26 -16 Z" />
        <path className={fx.relicFacet} d="M 0 -58 L 0 40 M -26 -16 L 26 -16" />
      </g>
    </>
  );
}

/** Most growth rings one Xxcha shell draws (the card places up to 4 PDS or mechs). */
export const CARAPACE_MAX = 4;
type Pt = [number, number];
/** A point at radius `r` and angle `deg` (0 = right, clockwise on screen). */
const polar = (r: number, deg: number): Pt => [r * Math.cos((deg * Math.PI) / 180), r * Math.sin((deg * Math.PI) / 180)];
const closed = (pts: Pt[]) => `M ${pts.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join(" L ")} Z`;
/** `pts` drawn toward their centroid by `f` (1 = the scute's own outline). */
function inset(pts: Pt[], f: number): Pt[] {
  const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length;
  const cy = pts.reduce((s, p) => s + p[1], 0) / pts.length;
  return pts.map(([x, y]) => [cx + (x - cx) * f, cy + (y - cy) * f]);
}

/** Radii of the shell (px, before the oval squash): central scute, costal scutes, marginal rim. */
const SHELL = { core: 20, costal: 48, margin: 60 };
/** The scutes that carry growth rings: the central one and the six costal ones around it. */
const SCUTES: Pt[][] = [
  seq(6, (i) => polar(SHELL.core, i * 60 + 30)),
  ...seq(6, (k) => [
    polar(SHELL.core, k * 60 + 30),
    polar(SHELL.costal, k * 60 + 30),
    polar(SHELL.costal, k * 60 + 60),
    polar(SHELL.costal, k * 60 + 90),
    polar(SHELL.core, k * 60 + 90),
  ]),
];
/** The twelve small marginal scutes along the rim. */
const MARGINALS: Pt[][] = seq(12, (k) => [
  polar(SHELL.costal, k * 30 + 30),
  polar(SHELL.margin, k * 30 + 30),
  polar(SHELL.margin, k * 30 + 60),
  polar(SHELL.costal, k * 30 + 60),
]);

/**
 * Xxcha - Xxekir Grom (place up to 4 PDS or mechs on planets you control): the defence is the
 * Xxcha's own shell. The Xxcha are shelled reptiles (`factions/base.json:938`, T-0043): over each
 * planet that got pieces a tortoise carapace, seen from above, settles (a central scute, six
 * costal scutes, twelve marginals along the rim), and the growth rings appear inside every scute
 * one by one: one ring for each unit the card really placed there (`heroUnits`, at most 4; an old
 * entry draws one). The plates lift like a visor to reveal the new garrison.
 */
function Carapace({ placed = 1, garrison, owner }: DrawProps) {
  const rings = Math.max(1, Math.min(CARAPACE_MAX, placed));
  return (
    <g data-rings={rings}>
      <g className={fx.garden}>
        {[-1, 1].map(side => (
          <g key={side} transform={`scale(${side} 1)`}>
            <path d="M0 37Q64 46 69 -26 Q66 27 86 13 Q63 55 0 49" fill="rgb(var(--shell-jade))" stroke="rgb(var(--shell-inlay))" />
            {seq(7, i => (
              <path key={i} transform={`rotate(${i * 13 - 21})`}
                d="M64 0Q62 -11 80 -20Q81 -6 64 0M64 0Q49 -7 52 -21Q64 -12 64 0"
                fill={i % 2 ? "rgb(var(--shell-scale))" : "rgb(var(--shell-tip))"} stroke="rgb(var(--shell-seam))" />
            ))}
          </g>
        ))}
      </g>
      <g className={fx.visor}>
      <g transform="scale(1.09 .91)">
      <ellipse className={fx.carapaceShade} rx={SHELL.margin + 6} ry={SHELL.margin + 6} />
      {MARGINALS.map((m, i) => (
        <path key={`m${i}`} className={fx.marginal} d={closed(m)} style={vars({ "--k": i % 6 })} />
      ))}
      {SCUTES.map((s, i) => (
        <path key={`s${i}`} className={fx.scute} d={closed(s)} style={vars({ "--k": i })} />
      ))}
      {seq(rings, (k) => (
        <g key={k} className={fx.growthRing} data-ring style={vars({ "--k": k })}>
          {SCUTES.map((s, i) => (
            <path key={i} className={fx.growthLine} d={closed(inset(s, 0.78 - k * 0.17))} />
          ))}
        </g>
      ))}
      <path className={fx.carapaceRim} d={closed(seq(12, (k) => polar(SHELL.margin, k * 30 + 30)))} />
      </g>
      </g>
      {garrison && (
        <g className={fx.garrison}>
          <ellipse cy={15} rx={51} ry={23} fill="rgb(var(--shell-well))" stroke="rgb(var(--shell-rim))" strokeWidth={2} />
          {garrison.map((unit, i) => (
            <g key={i} transform={`translate(${(i % 2 - (garrison.length > 1 ? .5 : 0)) * 40} ${garrison.length > 2 ? Math.floor(i / 2) * 32 - 7 : 9})`}>
              <Piece unit={unit} size={44} owner={signatureOwner(owner, undefined)} />
            </g>
          ))}
        </g>
      )}
    </g>
  );
}

/** Space units of the non-fighter ship types (Void Transference has no limit on those). */
const CAPITAL_SHIPS = ["ws", "fs", "dn", "ca", "cv", "dd"];
/** Every ship type of the board. */
const ALL_SHIPS = [...CAPITAL_SHIPS, "ff"];

/** The owner's ships of the given types standing in the system, one key per ship, at most `cap`. */
function fleetOf(tile: Tile, owner: MarkOwner | undefined, ids: string[], cap: number): string[] {
  const units = [owner?.faction, owner?.color].flatMap((key) => (key ? (tile.unitsByFaction[key] ?? []) : []));
  return ids
    .flatMap((id) => units.filter((u) => u.entityId === id).flatMap((u) => seq(Math.max(0, u.count), () => id)))
    .slice(0, cap);
}

/** Most real ships of one system the shadows follow (two ranks of them = `LEGION_MAX`). */
const LEGION_SHIPS = LEGION_MAX / LEGION_RANKS;

/**
 * Letnev — Darktalon Treilla (Void Transference: the fleet pool no longer limits non-fighter
 * ships). Behind the Letnev fleet of each system rank after rank of its own shadows comes out of
 * the dark: the Baron's armada that blots out a sun (`factions/base.json:341`, T-0043). Two ranks
 * of shadows for each real non-fighter ship standing there (at most 8), each the sprite of the
 * ship it follows, in black with a thin red rim; the first rank darker, the second fainter. They
 * stand only in free space (`legionSpots`): planets, names, values and counts stay readable.
 */
function Legion({ owner, shadows = [] }: DrawProps) {
  const sprite = owner?.color ? { color: owner.color, faction: owner.faction } : undefined;
  return (
    <>
      {shadows.map((s, i) => (
        <g key={i} transform={`translate(${s.x} ${s.y})`}>
          <g
            className={fx.legionShadow}
            data-shadow
            data-rank={s.rank}
            style={vars({ "--rank": s.rank, "--i": i % LEGION_SHIPS })}
          >
            <Piece unit={s.unit} owner={sprite} size={SHADOW.size} />
          </g>
        </g>
      ))}
    </>
  );
}

/** A technology card in Rin's tank (px) and the most columns the tank holds. */
export const TANK_CARD = { w: 30, h: 42, gap: 8 };
const TANK_COLS = 4;
/** Tank walls around the cards: side, top (cap + water surface), bottom (base). */
const TANK_PAD = { side: 14, top: 34, bottom: 24 };

/** Where card `i` of `n` stands in the tank (its centre), and the tank's size. Pure - tested. */
export function tankLayout(n: number): { w: number; h: number; cards: { x: number; y: number }[] } {
  const count = Math.max(0, n);
  // An empty tank (nothing swapped) keeps the size of a one-card tank.
  const cols = Math.min(TANK_COLS, Math.max(1, count));
  const rows = Math.max(1, Math.ceil(count / cols));
  const step = { x: TANK_CARD.w + TANK_CARD.gap, y: TANK_CARD.h + TANK_CARD.gap };
  const w = cols * step.x - TANK_CARD.gap + TANK_PAD.side * 2;
  const h = rows * step.y - TANK_CARD.gap + TANK_PAD.top + TANK_PAD.bottom;
  const cards = seq(count, (i) => {
    const row = Math.floor(i / cols);
    // The last row is centred when it is not full.
    const inRow = Math.min(cols, count - row * cols);
    const col = i % cols;
    return {
      x: (col - (inRow - 1) / 2) * step.x,
      y: -h / 2 + TANK_PAD.top + TANK_CARD.h / 2 + row * step.y,
    };
  });
  return { w, h, cards };
}

/** Bubbles rising through the tank (x share of the width, delay). */
const TANK_BUBBLES = seq(4, (i) => ({ x: ((i * 37) % 80) / 100 - 0.4, lag: i * 520 }));

/**
 * Jol-Nar - Rin, the Master's Legacy (Genetic Memory: replace each non-unit-upgrade technology
 * with one of the same colour). The Hylar are aquatic and their Universities are laboratories
 * under the sea (`factions/base.json:203`, T-0043): over the Jol-Nar home system one steel-capped
 * laboratory tank fills with water, and inside it each technology Rin swapped (`techs` = the
 * `tech` facts of the entry; none = every card kept, the tank stays empty) sinks away, dark,
 * while its replacement settles down through the water into the same place. The tank itself
 * breathes: Rin's gills flare as the memory comes back (cardLore.ts, jolnarhero).
 */
function LabTank({ techs = 0 }: DrawProps) {
  const { w, h, cards } = tankLayout(techs);
  const card = (old: boolean) => (
    <>
      <rect className={old ? fx.tankCardOld : fx.tankCard} x={-TANK_CARD.w / 2} y={-TANK_CARD.h / 2}
        width={TANK_CARD.w} height={TANK_CARD.h} rx={3} />
      <path d="M-11 -17H11M-11 17H11" stroke="currentColor" strokeWidth={3} />
      {old ? <path d="M0 -10L10 6H-10Z" fill="none" stroke="currentColor" strokeWidth={2} /> : (
        <g fill="none" stroke="currentColor" strokeWidth={1.5}>
          {[-60, 0, 60].map(angle => <ellipse key={angle} transform={`rotate(${angle})`} rx={4} ry={11} />)}
          <circle r={2} fill="white" />
        </g>
      )}
    </>
  );
  return (
    <g transform={`scale(${Math.min(1.36, 235 / h)})`}>
    <g className={fx.labTank}>
      {[-1, 1].map(side => (
        <g key={side} transform={`scale(${side} 1) translate(${w / 2 - 3} 0)`}>
          <g className={fx.gills}>
            {seq(6, i => (
              <g key={i} transform={`translate(0 ${i * 12 - 28}) rotate(${i * 13 - 32})`}>
                <path d="M0 -8Q33 -1 51 -24Q42 2 19 7L0 10Z" fill="url(#hylarGill)" stroke="rgb(var(--gill-edge))" />
                <path d="M0 -2Q34 -2 48 -20M0 3L26 -4" stroke="rgb(var(--gill-vein))" fill="none" />
              </g>
            ))}
          </g>
        </g>
      ))}
      <rect className={fx.tankGlass} x={-w / 2} y={-h / 2} width={w} height={h} rx={10} />
      <g className={fx.tankWater}>
        <rect className={fx.tankWaterBody} x={-w / 2 + 3} y={-h / 2 + 18} width={w - 6} height={h - 30} rx={6} />
        <path transform={`translate(0 ${-h / 2 + 18}) scale(${(w - 6) / 100} 1)`}
          d="M-50 0C-13 -13 14 12 50 0C27 20 -21 1 -50 4Z" fill="rgb(var(--tank-foam))" />
      </g>
      {TANK_BUBBLES.map((b, i) => (
        <circle
          key={i}
          className={fx.tankBubble}
          cx={b.x * w}
          cy={h / 2 - 16}
          r={2.5}
          style={vars({ "--lag": `${b.lag}ms`, "--rise": `${-(h - 44)}px` })}
        />
      ))}
      {cards.map((c, i) => (
        <g key={i} transform={`translate(${c.x} ${c.y})`} data-tech style={vars({ "--i": i % TANK_COLS })}>
          <g className={fx.tankOld}>{card(true)}</g>
          <g className={fx.tankNew}>{card(false)}</g>
        </g>
      ))}
      {[-1, 1].map(side => (
        <g key={side} transform={`scale(1 ${side}) translate(0 ${h / 2 - 2})`}>
          <rect className={fx.tankCap} x={-w / 2 - 6} y={-8} width={w + 12} height={16} rx={5} />
          <path d={`M${-w / 2} 1H${w / 2}M-19 1L0 14L19 1`} fill="rgb(var(--tank-frame))" stroke="rgb(var(--tank-rim))" strokeWidth={2} />
          <circle r={5} fill="rgb(var(--tank-lens))" stroke="rgb(var(--tank-rivet))" strokeWidth={2} />
        </g>
      ))}
    </g>
    </g>
  );
}

/** Most ships one flock draws (the ships that moved, evenly thinned out above it). */
export const FLOCK_MAX = 6;
/** Radius of the ring the flock settles on round the command token (a lone ship sits on it). */
const FLOCK_SLOT = 62;

/** The ships the hero really moved (fact `hero_ship`) as sprite keys, thinned out to `FLOCK_MAX`. */
export function flockKeys(ships: Record<string, number>): string[] {
  const all = Object.entries(ships).flatMap(([baseType, count]) =>
    Array.from({ length: Math.max(0, count) }, () => asyncOfBase(baseType)),
  );
  return all.length <= FLOCK_MAX ? all : seq(FLOCK_MAX, (i) => all[Math.floor((i * all.length) / FLOCK_MAX)]);
}

/** Degrees a ship turns on its way in. */
const FLOCK_SWEEP = 470;

/**
 * Where ship `i` of `n` ends (angle, radius) and the radius it starts from: all ships turn the same
 * way from outside the system and end on different slots round the token, so the flock reads as one
 * body folding in. Fixed numbers: everybody sees the same flight.
 */
export function flockOrbit(i: number, n: number) {
  return {
    slot: n === 1 ? 0 : -90 + (i * 360) / n,
    slotR: n === 1 ? 0 : FLOCK_SLOT,
    outer: 200 + (i % 3) * 14,
  };
}

/**
 * The tail a ship draws behind it, in the frame that turns with it (the ship at (0, 0) flies
 * towards +y round a centre on its left): a tapered crescent along the arc it has just flown,
 * wide at the ship and fading to a point. One filled shape, no polyline, so it stays smooth.
 */
const FLOCK_TAIL = (() => {
  const R = 130; // radius of the arc the tail follows
  const SPAN = 0.85; // radians of arc behind the ship (about two ship lengths)
  const WIDTH = 10; // half-width at the ship
  const steps = 10;
  const side = (sign: number) =>
    seq(steps + 1, (k) => {
      const phi = (k / steps) * SPAN;
      const w = WIDTH * (1 - k / steps) * sign;
      // Centre line (R(cos phi - 1), -R sin phi); its normal points away from the arc's centre.
      const x = R * (Math.cos(phi) - 1) + w * Math.cos(phi);
      const y = -R * Math.sin(phi) - w * Math.sin(phi);
      return `${x.toFixed(1)} ${y.toFixed(1)}`;
    });
  const left = side(1);
  const right = side(-1).reverse();
  return `M ${left.join(" L ")} L ${right.join(" L ")} Z`;
})();

/**
 * Argent Flight — Mirik Aun Sissiri (Helix Protocol). The Shikrai are birds and fly in flocks
 * (`factions/pok.json:3`, ANIMATIONS_LORE.md): the ships the hero really moved (`ships`, from the
 * `hero_ship` facts) swirl in from the dark as one murmuration, each drawing a short soft tail,
 * and settle round the command token that the card needs in the system (T-0043). Never more ships
 * than moved; no line is left on the board once they land.
 */
function Flock({ owner, ships = [] }: DrawProps) {
  const color = owner?.color;
  return (
    <>
      <g className={fx.flockToken} data-token>
        <path className={fx.flockTokenHex} d={hex(26)} />
      </g>
      <circle className={fx.flockPing} r={40} />
      {ships.map((unit, i) => {
        const { slot, slotR, outer } = flockOrbit(i, ships.length);
        return (
          // Turn, fly in, stay upright: the nested groups share one clock. The tail sits in the
          // turning frame, so it always trails the ship (a CSS offset path does not paint on a
          // foreignObject).
          <g key={i} transform={`rotate(${slot})`} style={vars({ "--i": i })} data-flight>
            <g className={fx.flockTurn} style={vars({ "--sweep": `${FLOCK_SWEEP}deg` })}>
              <g
                className={fx.flockRadial}
                data-radius={`${outer} ${slotR}`}
                style={vars({ "--r0": `${outer}px`, "--r1": `${slotR}px` })}
              >
                <path className={fx.flockTail} d={FLOCK_TAIL} fill="url(#fxFlockTail)" data-tail />
                {color ? (
                  <g
                    className={fx.flockUpright}
                    data-ship
                    style={vars({ "--sweep": `${FLOCK_SWEEP}deg`, "--slot": `${slot}deg` })}
                  >
                    <Piece unit={unit} owner={{ color, faction: owner.faction }} size={54} />
                  </g>
                ) : null}
              </g>
            </g>
          </g>
        );
      })}
    </>
  );
}

/**
 * Yin - Dannel of the Tenth commits up to 3 infantry. One gestation pod (Yin Spinner, `cardLore.ts`)
 * for each infantry really placed, hardly larger than its sprite and in the colours of the emblem:
 * it comes down, opens, its small golden light goes out and the soldier stands there. Nothing else:
 * the card is three men, not an army (user, 2026-12-04). `pods` are their numbers in the order of
 * landing over the whole board, `spots` are their free places on the planet (`podSpots`).
 */
function Drop({ owner, pods = [], spots = [] }: DrawProps) {
  const color = owner?.color;
  return (
    <g style={vars(YIN_COLORS)}>
      {pods.map((order, i) => (
        <g
          key={order}
          transform={`translate(${spots[i]?.x ?? 0} ${(spots[i]?.y ?? 0) + POD.height / 2})`}
          style={vars({ "--i": order })}
          data-part="pod"
        >
          {color ? (
            <g transform="translate(0 -23)">
              <g className={fx.yinSoldier}>
                <Piece unit="gf" owner={{ color, faction: owner.faction }} size={46} />
              </g>
            </g>
          ) : null}
          <g className={fx.yinPod}>
            <g transform="scale(0.58)">
              {YIN_EGG_HALVES.map(({ side, d }) => (
                <path key={side} className={fx.yinShell} d={d} style={vars({ "--side": side })} />
              ))}
              {/* Whole and smooth until it opens. */}
              <path className={fx.yinClosed} d={YIN_EGG} />
              <ellipse className={fx.yinCore} {...YIN_CORE} />
            </g>
          </g>
        </g>
      ))}
    </g>
  );
}

/** At most this many infantry the hero commits (the card). */
const MAX_HERO_INFANTRY = 3;

/** True when infantry of `owner` stands on a planet of the tile. */
function hasInfantry(tile: Tile, planet: string, owner: MarkOwner): boolean {
  const units = tile.planets[planet]?.unitsByFaction;
  return [owner.faction, owner.color].some(
    (key) => key && units?.[key]?.some((u) => u.entityId === "gf" && u.count > 0),
  );
}

/**
 * The pods of the Yin hero: planet -> their numbers in the order of landing, at most 3 over the whole
 * board (the card). The hero entry says how many landed where; an old entry does not, so one pod
 * stands for each planet it names, or for each planet of its systems with Yin infantry.
 */
export function heroPods(
  tiles: Tile[],
  run: MarkOwner & { planets?: string[]; heroUnits?: Record<string, number> },
): Record<string, number[]> {
  const pods: Record<string, number[]> = {};
  let next = 0;
  for (const tile of tiles) {
    for (const planet of Object.keys(tile.planets)) {
      const old = run.planets?.length ? run.planets.includes(planet) : hasInfantry(tile, planet, run);
      const landed = run.heroUnits ? (run.heroUnits[planet] ?? 0) : Number(old);
      const count = Math.min(Math.max(0, landed), MAX_HERO_INFANTRY - next);
      if (count > 0) pods[planet] = seq(count, (i) => next + i);
      next += Math.max(0, count);
    }
  }
  return pods;
}

/** L1Z1X — Dark Space Navigation: siatka heksów materializuje okręty, zakłócenia obrazu. */
function Warp({ owner, ships = [] }: DrawProps) {
  return (
    <>
      {LATTICE.map(({ x, y, lag }, i) => (
        <g key={i} transform={`translate(${x} ${y})`}>
          <path className={fx.warpCell} d={hex(25)} style={vars({ "--i": lag })} />
        </g>
      ))}
      {seq(4, (i) => (
        <path key={i} className={fx.warpHex} d={hex(150)} style={vars({ "--i": i })} />
      ))}
      {/* The eye: wide open while it looks for the place, only its rim once the ships are here. */}
      <g className={fx.warpEye}>
        <circle className={fx.warpLens} r={74} />
        <circle className={fx.warpRim} r={74} />
        <circle className={fx.warpIris} r={54} />
        <g className={ships.length > 0 ? fx.warpPupil : undefined} data-part="pupil">
          <circle className={fx.warpGlow} r={30} />
          <circle className={fx.warpCore} r={13} />
        </g>
      </g>
      {owner?.color
        ? ships.map((unit, i) => (
            <g key={i} transform={`translate(${WARP_SLOTS[i].x} ${WARP_SLOTS[i].y}) scale(${WARP_SLOTS[i].scale})`}>
              <g className={fx.warpShip} style={vars({ "--i": i })}>
                <Piece unit={unit} owner={{ color: owner.color ?? "", faction: owner.faction }} size={82} />
              </g>
            </g>
          ))
        : null}
      {seq(5, (i) => (
        <rect
          key={i}
          className={fx.glitch}
          x={-140 + ((i * 47) % 60)}
          y={-110 + i * 48}
          width={180 + ((i * 29) % 90)}
          height={6 + (i % 3) * 4}
          style={vars({ "--i": i })}
        />
      ))}
    </>
  );
}
/** Honeycomb of the Mindnet's machine space: three rings of cells round the centre. */
const LATTICE = seq(7, (q) => seq(7, (r) => ({ q: q - 3, r: r - 3 })))
  .flat()
  .filter(({ q, r }) => Math.abs(q + r) <= 3)
  .map(({ q, r }, i) => ({
    x: Number((q * 40.5).toFixed(1)),
    y: Number(((r + q / 2) * 46.8).toFixed(1)),
    lag: (i * 11) % 7,
  }));
/** Where the arriving ships stand: the first in the middle, the others on both sides of it. */
const WARP_SLOTS = [
  { x: 0, y: -4, scale: 1.5 },
  { x: -96, y: 34, scale: 1.1 },
  { x: 96, y: 34, scale: 1.1 },
];

/** The owner's ships really moved by the hero (fact `hero_ship`), flagship first, at most 3. */
function heroShipKeys(ships: Record<string, number>): string[] {
  return Object.entries(ships)
    .flatMap(([baseType, count]) =>
      Array.from({ length: Math.max(0, count) }, () => asyncOfBase(baseType)),
    )
    .slice(0, WARP_SLOTS.length);
}

/** The ships the hero may move (the card), as they stand in the chosen system, flagship first. */
function navigators(tile: Tile, owner: MarkOwner | undefined): string[] {
  const units = [owner?.faction, owner?.color].flatMap((key) => (key ? (tile.unitsByFaction[key] ?? []) : []));
  return ["fs", "dn"]
    .flatMap((id) => units.filter((u) => u.entityId === id).flatMap((u) => seq(Math.max(0, u.count), () => id)))
    .slice(0, WARP_SLOTS.length);
}

/** True when the owner has a space dock in the system (in space or on a planet). */
function hasDock(tile: Tile, owner: MarkOwner | undefined): boolean {
  const keys = [owner?.faction, owner?.color].filter((k): k is string => !!k);
  const lists = [tile.unitsByFaction, ...Object.values(tile.planets).map((p) => p.unitsByFaction)];
  return lists.some((by) => keys.some((k) => by?.[k]?.some((u) => u.entityId === "sd" && u.count > 0)));
}

/** The planet of `tile` where the owner's dock stands; `undefined` = in space (or none). */
function dockPlanet(tile: Tile, owner: MarkOwner | undefined): string | undefined {
  const keys = [owner?.faction, owner?.color].filter((k): k is string => !!k);
  return Object.entries(tile.planets).find(([, p]) =>
    keys.some((k) => p.unitsByFaction?.[k]?.some((u) => u.entityId === "sd" && u.count > 0)),
  )?.[0];
}

/**
 * Where the owner's dock next to `tile` stands (its planet, else the system centre), relative to
 * the tile centre; none = no dock near.
 */
function dockReach(
  tile: Tile,
  neighbors: Tile[] | undefined,
  owner: MarkOwner | undefined,
): { dx: number; dy: number } | undefined {
  const dock = (neighbors ?? []).find((n) => hasDock(n, owner));
  if (!dock) return undefined;
  const from = center(tile);
  const to = markPoint(dock, dockPlanet(dock, owner));
  return { dx: Math.round(to.x - from.x), dy: Math.round(to.y - from.y) };
}

/** The few rim pieces whose outer edge catches a glint once the glass has cooled. */
const glinting = (i: number) => i % 12 === 5;

/**
 * Saar — Gurno Aggero (Armageddon Relay). The floating dock next to the system fires its relay: the
 * dock's hexes tighten, a lance crosses from the dock's planet to the system, a brief flash, and the
 * blast leaves a band of glassed rock along the scorched edge of the system - the card's own
 * flavour is a hemisphere "scoured down to ash and bedrock" (`cardLore.ts:49`, T-0043). The band
 * glasses from the side the lance came in, glows white, cools through the Saar orange to amber
 * glass with a few fine cracks and glints. It passes under unit stacks but never lies on planets,
 * names, values or the system number (`glassRim`). `dock` is where the owner's dock stands;
 * without it (an old entry) the lance comes from above.
 */
function Relay({ dock, rim = [], rimShift = { x: 0, y: 0 } }: DrawProps) {
  const from = dock ?? { dx: 0, dy: -260 };
  const inFrom = (Math.atan2(from.dy, from.dx) * 180) / Math.PI;
  // How far round the rim from the lance's side (0 = first to glass, 1 = the far side).
  const sweep = (angle: number) => Math.abs(((angle - inFrom + 540) % 360) - 180) / 180;
  return (
    <>
      <g transform={`translate(${from.dx} ${from.dy})`} data-relay>
        {seq(2, (i) => (
          <path key={i} className={fx.relay} d={hex(70 - i * 24)} style={vars({ "--i": i })} />
        ))}
      </g>
      <path className={fx.relayBeam} d={`M ${from.dx} ${from.dy} L 0 0`} pathLength={100} />
      <path className={fx.relayLance} data-lance d={`M ${from.dx} ${from.dy} L 0 0`} pathLength={100} />
      <circle className={fx.relayCore} r={40} />
      <g transform={`translate(${rimShift.x} ${rimShift.y})`} data-crust>
        {rim.map((piece, i) => (
          <g
            key={i}
            className={fx.crustHeat}
            data-under={piece.under}
            style={vars({ "--sweep": sweep(piece.angle).toFixed(2) })}
          >
            {/* The glass (one gradient over the whole band), the heat on it that cools away, a fine crack. */}
            <path className={fx.crustPlate} data-plate d={piece.d} fill="url(#fxSaarGlass)" />
            <path className={fx.crustHot} d={piece.d} />
            <path className={fx.crustCrack} d={piece.edge} />
            {piece.crack && <path className={fx.crustCrack} d={piece.crack} data-crack />}
            {glinting(i) && <path className={fx.glint} d={piece.edge} data-glint />}
          </g>
        ))}
      </g>
    </>
  );
}

/** Naalu — C-Radium Geometry: oko psioniczne otwiera się, fale rozchodzą się w umysły rywali. */
function Psi() {
  return (
    <>
      {seq(4, (i) => (
        <circle key={i} className={fx.psiWave} r={70} style={vars({ "--i": i })} />
      ))}
      <g className={fx.eye}>
        <path className={fx.eyeLid} d="M -78 0 Q 0 -62 78 0 Q 0 62 -78 0 Z" />
        <circle className={fx.iris} r={24} />
        <ellipse className={fx.pupil} rx={5} ry={18} />
      </g>
    </>
  );
}

/** Cabal — Event Horizon: wir w doku, macki do sąsiednich systemów, okręty wciągane do środka. */
function Maw({ reach }: { reach: { dx: number; dy: number }[] }) {
  return (
    <>
      {reach.map((n, k) => {
        // Macka: łuk wygięty w bok (raz w lewo, raz w prawo), od wiru do środka sąsiada.
        const bend = k % 2 ? 0.28 : -0.28;
        const mx = n.dx / 2 - n.dy * bend;
        const my = n.dy / 2 + n.dx * bend;
        const d = `M 0 0 Q ${mx.toFixed(0)} ${my.toFixed(0)} ${n.dx} ${n.dy}`;
        return (
          <g key={k} style={vars({ "--k": k })}>
            <path
              className={fx.victimHex}
              d={HEX_PATH}
              transform={`translate(${n.dx - TILE_WIDTH / 2} ${n.dy - TILE_HEIGHT / 2})`}
            />
            <path className={fx.tendrilGlow} d={d} pathLength={100} />
            <path className={fx.tendril} d={d} pathLength={100} />
            {seq(4, (j) => (
              <circle
                key={j}
                className={fx.prey}
                r={5 - (j % 2) * 2}
                style={vars({ "--dx": `${n.dx * 0.92}px`, "--dy": `${n.dy * 0.92}px`, "--j": j })}
              />
            ))}
          </g>
        );
      })}
      <circle className={fx.mawHalo} r={150} fill="url(#fxMawHalo)" />
      <g className={fx.vortex}>
        <Ring n={6}>
          {() => <path className={fx.arm} d="M 0 -44 C 50 -60 96 -30 118 22" pathLength={100} />}
        </Ring>
      </g>
      <ellipse className={fx.accretion} rx={86} ry={30} />
      <circle className={fx.hole} r={46} />
      <circle className={fx.horizon} r={48} />
      <circle className={fx.snap} r={60} />
    </>
  );
}

/** Titans — Geoform: szczeliny magmy, rdzeń tytana w pancernych płytach, 3× SPACE CANNON. */
function Awaken() {
  return (
    <>
      {CRACKS.map((c, i) => (
        <path key={i} className={fx.crack} d={c} pathLength={100} style={vars({ "--i": i })} />
      ))}
      <circle className={fx.burst} r={110} />
      <circle className={fx.titanHalo} r={130} fill="url(#fxTitanHalo)" />
      <g className={fx.titan}>
        <Ring n={6}>{() => <path className={fx.plate} d="M -34 -58 L 34 -58 L 26 -92 L -26 -92 Z" />}</Ring>
        <circle className={fx.titanCore} r={42} fill="url(#fxTitanCore)" />
        <circle className={fx.titanEye} r={9} />
      </g>
      {[-22, 0, 22].map((a, i) => (
        <g key={i} transform={`rotate(${a})`}>
          <rect className={fx.lance} x={-5} y={-1000} width={10} height={950} style={vars({ "--i": i })} />
        </g>
      ))}
    </>
  );
}
const CRACKS = seq(8, (i) => {
  const a = (i * Math.PI * 2) / 8 + (i % 3) * 0.2;
  const pts = seq(5, (k) => {
    const r = 20 + k * 34;
    const wob = (k % 2 ? 1 : -1) * (8 + ((i * 7 + k * 13) % 14));
    return `${(Math.cos(a) * r - Math.sin(a) * wob).toFixed(0)} ${(Math.sin(a) * r + Math.cos(a) * wob).toFixed(0)}`;
  });
  return `M ${pts.join(" L ")}`;
});

/** Gradienty znaczników (kolor z `--tone` warstwy). */
export function MarkDefs() {
  const c = (color: string, opacity = 1) => ({ stopColor: color, stopOpacity: opacity });
  return (
    <defs>
      <radialGradient id="fxMawHalo">
        <stop offset="0%" style={c("rgb(0 0 0)", 0.95)} />
        <stop offset="40%" style={c("rgb(30 0 10)", 0.8)} />
        <stop offset="70%" style={c("rgb(var(--tone))", 0.35)} />
        <stop offset="100%" style={c("rgb(var(--tone))", 0)} />
      </radialGradient>
      <radialGradient id="fxTitanCore">
        <stop offset="0%" style={c("#fff")} />
        <stop offset="40%" style={c("rgb(255 200 225)")} />
        <stop offset="80%" style={c("rgb(var(--tone))")} />
        <stop offset="100%" style={c("rgb(120 20 70)")} />
      </radialGradient>
      <radialGradient id="fxTitanHalo">
        <stop offset="0%" style={c("rgb(var(--tone))", 0.6)} />
        <stop offset="60%" style={c("rgb(var(--tone))", 0.18)} />
        <stop offset="100%" style={c("rgb(var(--tone))", 0)} />
      </radialGradient>
      {/* Argent: a ship's tail, bright at the ship (bottom of its box), gone at the far end. */}
      <linearGradient id="fxFlockTail" x1="0" y1="1" x2="0" y2="0">
        <stop offset="0%" style={c("rgb(255 240 210)", 0.95)} />
        <stop offset="35%" style={c("rgb(var(--tone))", 0.8)} />
        <stop offset="100%" style={c("rgb(var(--tone))", 0)} />
      </linearGradient>
      {/* Saar: vitrified rock - smoky amber glass lit from the upper left, darkening to obsidian. */}
      <linearGradient id="fxSaarGlass" gradientUnits="userSpaceOnUse" x1="-130" y1="-130" x2="130" y2="130">
        <stop offset="0%" style={c("rgb(255 226 180)", 0.95)} />
        <stop offset="28%" style={c("rgb(var(--tone))", 0.85)} />
        <stop offset="55%" style={c("rgb(var(--tone))", 0.6)} />
        <stop offset="100%" style={c("rgb(40 26 18)", 0.75)} />
      </linearGradient>
      {/* Outline of a marked system: only the rim of the hex is tinted, the units in it stay readable. */}
      <linearGradient id="hylarGill" x2="1" y2=".5">
        <stop stopColor="rgb(var(--gill-root))" /><stop offset=".48" stopColor="rgb(var(--gill-mid))" /><stop offset="1" stopColor="rgb(var(--gill-tip))" />
      </linearGradient>
      <linearGradient id="hylarWater" x2="0" y2="1">
        <stop stopColor="rgb(var(--tank-surface))" /><stop offset=".48" stopColor="rgb(var(--tank-mid))" /><stop offset="1" stopColor="rgb(var(--tank-deep))" />
      </linearGradient>
      <linearGradient id="jadeScute" x2=".28" y2="1">
        <stop stopColor="rgb(var(--shell-glint))" /><stop offset=".25" stopColor="rgb(var(--shell-mid))" /><stop offset="1" stopColor="rgb(var(--shell-deep))" />
      </linearGradient>
      <radialGradient id="fxHexRim">
        <stop offset="80%" style={c("rgb(var(--tone))", 0)} />
        <stop offset="100%" style={c("rgb(var(--tone))", 0.36)} />
      </radialGradient>
    </defs>
  );
}

/** Faction signatures (RULES.md 64.5) are drawn by the shared glyphs - one style for the
 * map and the battle window (`shared/ui/SignatureMarks`). */
const isGlyph = (mark: string): mark is SignatureGlyphName =>
  (SIGNATURE_GLYPHS as string[]).includes(mark);

/** The player a run belongs to, as `HeroFxRun` carries it. */
type MarkOwner = { faction: string | null; color: string | null };

/** What a hero drawing may use besides its place; most need none of it. */
type DrawProps = {
  owner?: MarkOwner;
  /** Pods of the Yin hero on this planet (`heroPods`). */
  pods?: number[];
  /** Where these pods stand, from the middle of the planet. */
  spots?: { x: number; y: number }[];
  /** Ships a mark draws: flagship and dreadnoughts (L1Z1X), the moved flock (Argent). */
  ships?: string[];
  /** The Letnev shadows of this system and where they stand (`legionSpots`). */
  shadows?: LegionShadow[];
  /** Where the owner's dock stands, relative to this system (Saar's relay). */
  dock?: { dx: number; dy: number };
  /** Saar's band of glass along the free rim of the system (`glassRim`), from the tile centre... */
  rim?: RimPiece[];
  /** ...and where the tile centre is from the mark's spot. */
  rimShift?: { x: number; y: number };
  /** Units the hero really placed on this planet (Xxcha's shell: one growth ring each). */
  placed?: number;
  garrison?: string[];
  /** Technologies the hero swapped (Rin's tank: one card each). */
  techs?: number;
};

/** The units a signature note placed, as sprite keys in placing order (RULES.md 64.5). */
export function signatureUnits(units: Record<string, number> | undefined): string[] | undefined {
  if (units === undefined) return undefined;
  return Object.entries(units).flatMap(([baseType, count]) =>
    Array.from({ length: Math.max(0, count) }, () => asyncOfBase(baseType)),
  );
}

function signatureOwner(
  owner: MarkOwner | undefined,
  units: Record<string, number> | undefined,
): SignatureOwner | undefined {
  if (!owner?.color) return undefined;
  return { color: owner.color, faction: owner.faction, units: signatureUnits(units) };
}

/** What the run's notes say about one mark: `undefined` = an old entry, `{}` = nothing placed. */
function unitsAt(
  units: SignatureUnits[] | undefined,
  planet: string | undefined,
): Record<string, number> | undefined {
  if (units === undefined) return undefined;
  return units.find((entry) => (entry.planet ?? null) === (planet ?? null))?.units;
}

/** Marks that share a system are drawn smaller, so that one does not cover the other's planet. */
const glyphScale = (marks: number) => MAP_GLYPH_SCALE * (marks > 2 ? 0.55 : marks > 1 ? 0.72 : 1);

/**
 * Whose infantry Indoctrination replaced. The note's `victim` wins (RULES.md 64.5); without it
 * (an old entry) it is the other side of the ground combat on that planet: its controller, else
 * another player with ground forces there.
 */
function rivalOn(tile: Tile, planet: string | undefined, owner: MarkOwner | undefined): string | undefined {
  const spot = planet ? tile.planets[planet] : undefined;
  if (!spot) return undefined;
  const foreign = (key: string) => key !== owner?.faction && key !== owner?.color;
  if (spot.controlledBy && foreign(spot.controlledBy)) return spot.controlledBy;
  return Object.entries(spot.unitsByFaction ?? {}).find(
    ([key, units]) => foreign(key) && units.some((u) => (u.entityId === "gf" || u.entityId === "mf") && u.count > 0),
  )?.[0];
}

/** A player of the document; the map names players by faction (or by colour). */
type MarkPlayer = { faction?: string | null; color?: string | null };

function rivalOwner(players: MarkPlayer[] | undefined, key: string | undefined): SignatureOwner | undefined {
  const player = key ? players?.find((p) => p.faction === key || p.color === key) : undefined;
  return player?.color ? { color: player.color, faction: player.faction } : undefined;
}

/** The victim the note names (already resolved by the stage), as a sprite owner. */
function victimOwner(victim: MarkOwner | null | undefined): SignatureOwner | undefined {
  return victim?.color ? { color: victim.color, faction: victim.faction } : undefined;
}

// Own components in the layer: Nova Seed, Stellar Converter, Creuss (`CreussFxMarks`), Empyrean
// (`EmpyreanFxMarks`), Nomad (`NomadFxMarks`), Yssaril (`YssarilFxMarks`), Firmament (`FirmamentFxMarks`).
type TileMark = Exclude<FxMark, "nova" | "converter" | "rift" | "portal" | "voidwing" | "tether" | "timewarp" | "memoria" | "memoriaII" | "keyhole" | "benediction" | "devour" | "overwing" | "covenant" | "archon" | "wavefunction" | "tide" | "dive" | "apollo" | "fragment" | "breach" | "sever" | "signal" | "survival" | "dispatch" | "coil" | "orchestra" | "eternity">;
const DRAW: Record<
  Exclude<TileMark, "maw" | SignatureGlyphName | keyof typeof ENCORE_BOARD_FX>,
  (props: DrawProps) => ReactNode
> = {
  bloom: Bloom,
  beam: Beam,
  coins: Coins,
  slash: Slash,
  crown: Crown,
  forge: Forge,
  carapace: Carapace,
  legion: Legion,
  labtank: LabTank,
  flock: Flock,
  drop: Drop,
  warp: Warp,
  relay: Relay,
  psi: Psi,
  awaken: Awaken,
  // Prototype War Sun II (PAX) supernova, a fact signature (T-0213): an empty mark, the tile draws it.
  warsunnova: WarSunNova,
};

/** Znacznik bohatera w jednym systemie: poświata heksu + rysunek frakcji. */
export function Mark({
  mark,
  tile,
  index,
  planet,
  neighbors = [],
  owner,
  units,
  players,
  victim,
  pods,
  heroShips,
  placed,
  heroTechs,
  marks = 1,
  outline = true,
}: {
  mark: Exclude<TileMark, keyof typeof ENCORE_BOARD_FX>;
  tile: Tile;
  index: number;
  /** The planet the effect happens on (RULES.md 64.5); without it the mark keeps the system centre. */
  planet?: string;
  /** Sąsiednie kafle (Cabal: macki sięgają do nich). */
  neighbors?: Tile[];
  /** Whose units a signature shows. */
  owner?: MarkOwner;
  /** What the note says was placed (base types with counts); `{}` = nothing. */
  units?: Record<string, number>;
  /** The players of the game: a signature that shows a rival's unit needs its colour. */
  players?: MarkPlayer[];
  /** The player the effect took a piece from (RULES.md 64.5), resolved by the stage; without it
   *  the mark guesses from the planet. */
  victim?: MarkOwner | null;
  /** Pods of the Yin hero on this planet (`heroPods`). */
  pods?: number[];
  /** Ships a hero really moved (L1Z1X); without it the owner's ships in the system are drawn. */
  heroShips?: Record<string, number>;
  /** Units the hero really placed on this mark's planet (Xxcha's shell). */
  placed?: number;
  /** Technologies the hero swapped (Rin's tank). */
  heroTechs?: number;
  /** How many marks this system gets, and whether this one draws the outline of the hex. */
  marks?: number;
  outline?: boolean;
}) {
  const c = markPoint(tile, planet);
  // The hero fact counts pieces, not types. Only show sprites when the garrison on
  // the resolved board proves the composition; never pick arbitrarily from a mixed force.
  const defenders = mark === "carapace" && planet && placed
    ? (tile.planets[planet]?.unitsByFaction?.[owner?.faction ?? ""] ?? [])
        .filter(u => u.entityId === "mf" || u.entityId === "pd")
        .flatMap(u => seq(u.count, () => u.entityId))
    : [];
  const signature = isGlyph(mark);
  const Draw = mark === "maw" || signature ? null : DRAW[mark];
  return (
    <g
      className={base.mark}
      data-mark={mark}
      data-planet={planet}
      // Kolejne systemy odpalają z lekkim przesunięciem — fala zamiast jednego błysku.
      style={vars({ "--d": `${Math.min(index, 12) * 90}ms` })}
    >
      {/* The war sun supernova is drawn by the tile under its units (T-0213): no outline here. */}
      {outline && mark !== "warsunnova" && (
        <path
          className={base.hexRim}
          // The Yin hero is as quiet as a signature: the thin line.
          data-hero={signature || mark === "drop" ? undefined : true}
          d={HEX_PATH}
          transform={`translate(${tile.properties.x} ${tile.properties.y})`}
        />
      )}
      <g data-spot transform={`translate(${c.x} ${c.y})`}>
        {signature ? (
          <SignatureGlyph
            name={mark}
            surface="map"
            owner={signatureOwner(owner, units)}
            rival={victimOwner(victim) ?? (mark === "starlancer" ? undefined : rivalOwner(players, rivalOn(tile, planet, owner)))}
            scale={mark === "terraces" || mark === "avernus" ? 1 : glyphScale(marks)}
          />
        ) : Draw ? (
          <Draw
            owner={owner}
            pods={pods}
            spots={planet && pods ? podSpots(tile, planet, pods.length) : undefined}
            ships={
              mark === "warp"
                ? heroShips
                  ? heroShipKeys(heroShips)
                  : navigators(tile, owner)
                : mark === "flock"
                  ? heroShips
                    ? flockKeys(heroShips)
                    : fleetOf(tile, owner, ALL_SHIPS, FLOCK_MAX)
                  : undefined
            }
            shadows={mark === "legion" ? legionSpots(tile, fleetOf(tile, owner, CAPITAL_SHIPS, LEGION_SHIPS)) : undefined}
            dock={mark === "relay" ? dockReach(tile, neighbors, owner) : undefined}
            rim={mark === "relay" ? glassRim(tile) : undefined}
            rimShift={mark === "relay" ? { x: center(tile).x - c.x, y: center(tile).y - c.y } : undefined}
            placed={placed}
            garrison={defenders.length === placed ? defenders : undefined}
            techs={heroTechs}
          />
        ) : (
          <Maw
            reach={neighbors.map((n) => {
              const nc = center(n);
              return { dx: nc.x - c.x, dy: nc.y - c.y };
            })}
          />
        )}
      </g>
    </g>
  );
}

/**
 * Marks of one system: one per named planet (RULES.md 64.5 - a signature names the planet it is
 * about), or a single mark at the system centre when no planet is known. At most
 * `MAX_MARKS_PER_SYSTEM` marks, all in the same system.
 */
export function TileMarks({
  mark,
  tile,
  index,
  planets,
  units,
  neighbors,
  owner,
  players,
  victim,
  pods,
  heroShips,
  heroUnits,
  heroTechs,
}: {
  mark: Parameters<typeof Mark>[0]["mark"];
  tile: Tile;
  index: number;
  planets?: string[];
  units?: SignatureUnits[];
  neighbors?: Tile[];
  owner?: MarkOwner;
  players?: MarkPlayer[];
  /** The player the signature took a piece from (RULES.md 64.5), resolved by the stage. */
  victim?: MarkOwner | null;
  /** The pods of the Yin hero, all planets of the run (`heroPods`): its marks stand on these. */
  pods?: Record<string, number[]>;
  /** Flagship and dreadnoughts the hero really moved (L1Z1X); without it the board's own. */
  heroShips?: Record<string, number>;
  /** Units the hero really placed, per planet (Xxcha's shell grows one ring per unit). */
  heroUnits?: Record<string, number>;
  /** Technologies the hero swapped (Rin's tank). */
  heroTechs?: number;
}) {
  const named = mark === "avernus" ? ["avernus"] : tilePlanets(pods ? Object.keys(pods) : planets, tile);
  const spots: (string | undefined)[] = named.length > 0 ? named : [undefined];
  return (
    <>
      {spots.map((planet, i) => (
        <Mark
          key={planet ?? "system"}
          mark={mark}
          tile={tile}
          index={index + i}
          planet={planet}
          units={unitsAt(units, planet)}
          neighbors={neighbors}
          owner={owner}
          players={players}
          victim={victim}
          pods={planet ? pods?.[planet] : undefined}
          heroShips={heroShips}
          placed={planet ? heroUnits?.[planet] : undefined}
          heroTechs={heroTechs}
          marks={spots.length}
          outline={i === 0}
        />
      ))}
    </>
  );
}
