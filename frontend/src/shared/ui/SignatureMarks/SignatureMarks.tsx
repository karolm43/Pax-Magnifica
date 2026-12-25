/**
 * Faction signature glyphs (RULES.md 64.5) - the drawings of every faction signature, on the map
 * and in the battle window, in one shared visual language (`SignatureMarks.module.css`).
 *
 * Every glyph is drawn around (0, 0) in roughly a 200 x 200 box and follows the same three-act
 * choreography on a 12-beat clock: a charge (the shared `Frame` halo), an impact beat (the shared
 * frame ring) and a settle. Battle glyphs face +x ("towards the enemy"); the battle layer mirrors
 * them for the other side. Only `--tone` colours a glyph - no image or sound assets here.
 *
 * Rule for the drawings: an element that scales or rotates never carries an SVG `transform`
 * attribute (its transform-origin is its own box); place it with x/y or a wrapping `<g>`.
 *
 * On both surfaces a unit is the game's own sprite in the owner's colour (`Piece`) and every shape has
 * a dark edge. On the map (`surface="map"`) the glyph is drawn larger with heavier strokes, and it keeps
 * the middle of the planet free (or leaves it after a moment): unit counts stand there.
 */
import { useId, type CSSProperties, type ReactElement } from "react";

import { getColorAlias } from "@/entities/lookup/colors";
import { Unit } from "@/shared/ui/Unit";
import { assetUrl } from "@/shared/assets/resolveAsset";
import art from "./FieldArt.module.css";
import { getPlanetData } from "@/entities/lookup/planets";
import s from "./SignatureMarks.module.css";
import { YIN_COLORS, YIN_CORE, YIN_EGG, YIN_EGG_HALVES } from "./yinEgg";

/** Whose units a map glyph shows. */
export type SignatureOwner = {
  color: string;
  faction?: string | null;
  /** Units the effect placed, as sprite keys in placing order (RULES.md 64.5); `[]` = nothing,
   *  absent = an old entry with no field (the glyph keeps its default specimen). */
  units?: string[];
};

/**
 * `rival` = whose unit the effect takes (Indoctrination). `surface`: a glyph drawn on both turns
 * its ships to the fleet angle only in the battle window (on the map the sprites stand as they do).
 */
type GlyphProps = { owner?: SignatureOwner; rival?: SignatureOwner; surface?: "map" | "battle"; planet?: string };

type Vars = Record<string, string | number>;

/** Timing on the 12-beat clock: start beat, length in beats, extra custom properties. */
const t = (at: number, len: number, v: Vars = {}): CSSProperties =>
  ({ "--at": at, "--len": len, ...v }) as CSSProperties;
const cx = (...names: string[]) => names.join(" ");
const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));

const hex = (r: number) =>
  `${seq(6, (i) => {
    const a = (Math.PI / 3) * i;
    return `${i ? "L" : "M"} ${(r * Math.cos(a)).toFixed(1)} ${(r * Math.sin(a)).toFixed(1)}`;
  }).join(" ")} Z`;

// Shared silhouettes: one ship, one infantry, one structure, one card, one die for every faction.
const CHEVRON = "M 0 -16 L 12 10 L 0 3 L -12 10 Z";
const SHIP = "M -16 -9 L 16 0 L -16 9 L -9 0 Z";
const PDS = "M -10 12 L 0 -14 L 10 12 Z";
const DOCK = "M -18 10 L -18 -8 L -10 -8 L -10 2 L 10 2 L 10 -8 L 18 -8 L 18 10 Z";

/** The shared frame: a charge halo under every glyph and the impact ring at `impact`. */
function Frame({ impact, r = 58 }: { impact: number; r?: number }) {
  return (
    <>
      <circle className={cx(s.halo, s.bloom)} r={r + 22} style={t(0, 5, { "--o": 0.9 })} />
      <circle className={cx(s.stroke, s.ring)} r={r} style={t(impact, 4, { "--s1": 1.7 })} />
    </>
  );
}

/** Plain silhouettes for a piece whose owner has no colour (a player that left the document). */
const SILHOUETTE: Record<string, string> = { gf: CHEVRON, pd: PDS, sd: DOCK };

/**
 * One unit on the map: the real sprite in the owner's colour, centred on (0, 0) in a `size` box.
 * `ghost` = an after-image of it.
 */
export function Piece({
  unit,
  owner,
  size = 38,
  ghost = false,
  heading,
}: {
  unit: string;
  owner?: SignatureOwner;
  size?: number;
  ghost?: boolean;
  /** Fixed angle of the sprite (deg): a ship in the battle window faces the enemy, it never turns. */
  heading?: number;
}) {
  if (!owner) return <path className={ghost ? s.fillSoft : s.body} d={SILHOUETTE[unit] ?? SHIP} />;
  return (
    <foreignObject className={s.piece} data-unit={unit} data-ghost={ghost || undefined} x={-size / 2} y={-size / 2} width={size} height={size}>
      <div
        className={s.pieceBox}
        style={{ "--unit-fit": `${size}px`, transform: heading ? `rotate(${heading}deg)` : undefined } as CSSProperties}
      >
        <Unit
          unitType={unit}
          colorAlias={getColorAlias(owner.color)}
          faction={owner.faction ?? undefined}
          scaleSprite
          showFactionTokens={false}
        />
      </div>
    </foreignObject>
  );
}

function Card({ x = 0, y = 0 }: { x?: number; y?: number }) {
  return <rect x={x - 15} y={y - 21} width={30} height={42} rx={4} />;
}

function Die({ x, y, size = 30 }: { x: number; y: number; size?: number }) {
  return <rect x={x - size / 2} y={y - size / 2} width={size} height={size} rx={size * 0.2} />;
}

// =============================================================================== map glyphs

/**
 * Muaat Star Forge: the war sun's core swells white-hot, forged ships fly out on ember trails. The
 * note says which units were placed - 2 fighters or 1 destroyer (RULES.md 64.5); an old entry
 * without the field shows the card's first option, 2 fighters.
 */
function StarForge({ owner }: GlyphProps) {
  const units = owner?.units ?? ["ff", "ff"];
  const angleOf = (i: number) => (units.length > 1 ? -58 + (i * 116) / (units.length - 1) : -45);
  return (
    <>
      <Frame impact={3} />
      <g className={s.fadeOut} style={t(6.5, 2.5)}>
        <circle className={cx(s.fillHot, s.pop)} r={20} style={t(0, 3)} />
      </g>
      <circle className={cx(s.strokeBold, s.ring)} r={30} style={t(1, 4, { "--s1": 2.2 })} />
      {units.map((unit, i) => {
        const angle = angleOf(i);
        const a = (angle * Math.PI) / 180;
        const [x, y] = [Math.sin(a) * 62, -Math.cos(a) * 62];
        return (
          <g key={`${unit}-${i}`}>
            <g transform={`rotate(${angle})`}>
              {[-7, 0, 7].map((dx) => (
                <path key={dx} className={cx(s.strokeHot, s.drawOut)} d={`M ${dx / 2} -22 L ${dx} -50`} pathLength={100} style={t(3 + i * 0.4, 5)} />
              ))}
            </g>
            <g transform={`translate(${x.toFixed(1)} ${y.toFixed(1)})`}>
              <g className={s.arrive} style={t(3 + i * 0.4, 3, { "--tx": `${(-x).toFixed(1)}px`, "--ty": `${(-y).toFixed(1)}px` })}>
                <Piece unit={unit} owner={owner} size={unit === "dd" ? 50 : 32} />
              </g>
            </g>
          </g>
        );
      })}
    </>
  );
}

/** Sol Orbital Drop: two heavy capsules burn in, punch into the planet, the placed infantry stand up. */
function OrbitalDrop({ owner }: GlyphProps) {
  const units = owner?.units ?? ["gf", "gf"];
  return (
    <>
      <Frame impact={3.5} />
      {[-34, 34].map((x, i) => (
        <g key={x} transform={`translate(${x} 4)`}>
          <ellipse className={cx(s.stroke, s.ring)} cy={16} rx={26} ry={9} style={t(3.5 + i * 0.6, 3)} />
          <ellipse className={cx(s.fillHot, s.flash)} cy={16} rx={20} ry={7} style={t(3.5 + i * 0.6, 2)} />
          <g className={s.fadeOut} style={t(4.8 + i * 0.6, 1)}>
            <g className={s.fall} style={t(i * 0.6, 3.5, { "--ty": "-130px", "--e": "cubic-bezier(0.4, 0.1, 0.8, 0.7)" })}>
              <path className={s.strokeHot} d="M -7 -60 L -7 -24 M 0 -78 L 0 -28 M 7 -60 L 7 -24" />
              <path className={s.body} d="M -13 -14 Q 0 -32 13 -14 L 13 8 L 0 20 L -13 8 Z" />
              <path className={s.strokeHot} d="M -6 -6 L 6 -6" />
            </g>
          </g>
          <g className={s.rise} style={t(5 + i * 0.6, 2, { "--ty": "14px" })}>
            {units[i] ? <Piece unit={units[i]} owner={owner} /> : null}
          </g>
        </g>
      ))}
    </>
  );
}

/** L1Z1X Assimilate: circuit paths crawl inward, glitch bands tear the tile, a scan ring flips it. */
function Assimilate() {
  return (
    <>
      <Frame impact={5} />
      {seq(6, (i) => (
        <g key={i} transform={`rotate(${i * 60})`}>
          <path className={cx(s.stroke, s.draw)} d="M 0 -86 L 0 -56 L 18 -42 L 18 -24" pathLength={100} style={t(i * 0.25, 3)} />
        </g>
      ))}
      {seq(3, (i) => (
        <rect key={i} className={cx(s.fillSoft, s.glitch)} x={-70} y={-28 + i * 22} width={140} height={6} style={t(3 + i * 0.3, 2)} />
      ))}
      <path className={cx(s.fillTone, s.pop)} d={hex(18)} style={t(5, 2)} />
      <circle className={cx(s.strokeBold, s.ring)} r={44} style={t(5, 4, { "--s1": 1.3 })} />
    </>
  );
}

/** Titans Awaken: the sleeper rune turns and cracks, the placed units rise out of the planet. */
function Sleeper({ owner }: GlyphProps) {
  const units = owner?.units ?? ["pd"];
  return (
    <>
      <Frame impact={3.5} />
      <circle className={cx(s.strokeDash, s.spin)} r={46} style={t(0, 9, { "--rot": "120deg" })} />
      {seq(6, (i) => (
        <g key={i} transform={`rotate(${i * 60 + 20})`}>
          <path className={cx(s.strokeHot, s.drawOut)} d="M -2 -27 L 5 -35 L -3 -43 L 4 -54" pathLength={100} style={t(1.2 + i * 0.2, 7)} />
        </g>
      ))}
      <circle className={cx(s.fillHot, s.flash)} cy={-16} r={26} style={t(3.5, 2.5)} />
      {units.map((unit, i) => (
        <g key={`${unit}-${i}`} transform={`translate(${((i - (units.length - 1) / 2) * 30).toFixed(1)} -24)`}>
          <g className={s.rise} style={t(3.5 + i * 0.5, 3, { "--ty": "40px" })}>
            <Piece unit={unit} owner={owner} size={50} />
          </g>
        </g>
      ))}
    </>
  );
}

/** Edict: drag the defeated player's token into a vacant fleet slot. */
function Edict({ rival }: GlyphProps) {
  return (
    <g className={art.art}>
      <g transform="translate(-60 0)">
        <path d="M-65 41L0 -69L65 41Z" fill="#190c21" stroke="#f8c56d" strokeWidth="4"
          className={s.arrive} style={t(0, 2, {"--tx": "-36px"})} />
        <circle className={cx(s.ring, s.strokeHot)} r="46" style={t(6.5, 4)} />
        <g className={art.claim}>
          <path d="M-50 30L0 -53L50 30Z" fill="#541322" stroke="#ffb58e" strokeWidth="3" />
          {rival && <image href={assetUrl(`/command_token/command_${getColorAlias(rival.color)}.png`)} x="-48" y="-55" width="96" height="87" />}
          {[-1, 1].map((side) => (
            <g key={side} transform={`scale(${side} 1)`}>
              <path className={s.arrive} style={t(2, 1.8, {"--tx":"28px"})}
                d="M21 -36L57 23L38 35L41 20L19 -15Z" fill="#b62943" stroke="#ffd59b" strokeWidth="2" />
            </g>
          ))}
        </g>
      </g>
    </g>
  );
}

/** One thread wound round an egg from the foot to the top: half a turn behind, half in front. */
const COILS = seq(6, (i) => {
  const width = (k: number) => 22 * Math.sqrt(Math.max(0, 1 - ((k - 2.6) / 4.2) ** 2));
  const y = (k: number) => 26 - k * 9.5;
  const point = (side: number, k: number) => `${(side * width(k)).toFixed(1)} ${y(k).toFixed(1)}`;
  return {
    back: `M ${point(1, i)} Q 0 ${(y(i) - 10).toFixed(1)} ${point(-1, i + 0.4)}`,
    front: `M ${point(-1, i + 0.4)} Q 0 ${(y(i) + 8).toFixed(1)} ${point(1, i + 1)}`,
  };
});

/**
 * Yin Indoctrination: the genetic spinner loom (Brother Omar, `cardLore.ts`) winds its thread round
 * the rival soldier until he is inside the egg - the Yin, "from which all the Brotherhood were
 * made" - and the unit the note names comes out of it in the Yin player's colour. No shared frame
 * here: its halo and ring would read as a saint's halo round the soldier. The colours are the emblem's
 * and the opening has no flash: as quiet as the Yin hero (user, 2026-12-04).
 */
function Indoctrinate({ owner, rival }: GlyphProps) {
  const unit = (owner?.units ?? ["gf"])[0];
  return (
    <g transform="translate(0 -24)" style={YIN_COLORS as CSSProperties}>
      <circle className={cx(s.shade, s.fadeIn)} r={40} style={t(0, 1.5)} />
      {COILS.map(({ back }, i) => (
        <g key={i} className={s.fadeOut} style={t(4.8, 0.6)}>
          <path className={cx(s.stroke, s.draw)} d={back} pathLength={100} style={t(1.2 + i * 0.5, 0.35, { "--e": "linear" })} />
        </g>
      ))}
      <g className={s.fadeOut} style={t(4.6, 0.6)} data-part="rival">
        <g className={s.rise} style={t(0, 1.2, { "--ty": "10px" })}>
          <Piece unit="gf" owner={rival} size={50} />
        </g>
      </g>
      {COILS.map(({ front }, i) => (
        <g key={i} className={s.fadeOut} style={t(4.8, 0.6)}>
          <path className={cx(s.strokeBold, s.draw)} d={front} pathLength={100} style={t(1.45 + i * 0.5, 0.35, { "--e": "linear" })} />
        </g>
      ))}
      {/* The thread that feeds the coils, from the loom above. */}
      <path className={cx(s.stroke, s.drawOut)} d="M 74 -86 C 30 -84 60 -44 26 0" pathLength={100} style={t(0.6, 5)} />
      <g transform="translate(0 33) scale(0.68)" data-part="egg">
        {YIN_EGG_HALVES.map(({ side, d }) => (
          <g key={side} className={s.fadeIn} style={t(6, 0.2)}>
            <path
              className={cx(s.yinShell, s.shell)}
              d={d}
              style={t(6.8, 3, { "--tx": `${side * 20}px`, "--ty": "4px", "--rot": `${side * 36}deg` })}
            />
          </g>
        ))}
        {/* Whole and smooth until it cracks. */}
        <g className={s.fadeOut} style={t(6.2, 0.2)}>
          <path className={cx(s.yinShell, s.fadeIn)} d={YIN_EGG} style={t(4.4, 0.8)} />
        </g>
        <g className={s.fadeOut} style={t(6.6, 0.6)}>
          <ellipse className={cx(s.yinCore, s.fadeIn)} {...YIN_CORE} style={t(4.8, 0.8)} />
        </g>
      </g>
      <g className={s.fadeIn} style={t(7, 1.4)} data-part="brother">
        {unit ? <Piece unit={unit} owner={owner} size={unit === "mf" ? 58 : 50} /> : null}
      </g>
    </g>
  );
}

/**
 * Naalu Foresight: the ships that moved slip in from the neighbouring system, violet after-images
 * blink out behind them, a strategy token clicks into place.
 */
function Foresight({ owner }: GlyphProps) {
  const ships = (owner?.units ?? ["ca"]).slice(0, 3);
  return (
    <>
      <Frame impact={5} />
      {seq(2, (i) => (
        <circle key={i} className={cx(s.stroke, s.ring)} r={36} style={t(2 + i * 0.8, 3)} />
      ))}
      {ships.map((unit, k) => {
        const [x, y] = [(k - (ships.length - 1) / 2) * 44, -26 + (k % 2) * 12];
        return (
          <g key={k} transform={`translate(${x} ${y})`}>
            {seq(3, (i) => (
              <g key={i} transform={`translate(${72 - i * 22} ${48 - i * 14})`}>
                <g className={s.depart} style={t(0.4 + i * 0.9, 4, { "--tx": "-18px", "--ty": "-12px", "--e": "linear" })}>
                  <Piece unit={unit} owner={owner} size={44} ghost />
                </g>
              </g>
            ))}
            <g className={s.arrive} style={t(2.4, 2.4, { "--tx": "18px", "--ty": "12px" })}>
              <Piece unit={unit} owner={owner} size={44} />
            </g>
          </g>
        );
      })}
      <g transform="translate(0 34)">
        <g className={s.fall} style={t(4.5, 1.5, { "--ty": "-50px" })}>
          <path className={s.body} d={hex(22)} />
          <path className={s.strokeHot} d="M -8 0 L 0 -11 L 8 0 L 0 11 Z" />
        </g>
      </g>
    </>
  );
}

/** Arborec Mitosis: a spore puff, a vine curls round the planet, its pod splits and bears the unit. */
function Mitosis({ owner }: GlyphProps) {
  const unit = (owner?.units ?? ["gf"])[0];
  return (
    <>
      <Frame impact={4.5} />
      {seq(8, (i) => (
        <g key={i} transform={`rotate(${i * 45})`}>
          <circle className={cx(s.fillTone, s.depart)} cy={-16} r={4.5} style={t(i * 0.1, 4, { "--ty": "-40px" })} />
        </g>
      ))}
      <path className={cx(s.strokeBold, s.draw)} d="M 4 42 C -34 44 -50 8 -36 -18 C -26 -38 0 -46 22 -36" pathLength={100} style={t(1, 3.5)} />
      {["M -44 8 Q -62 4 -60 -14 Q -44 -10 -44 8 Z", "M -22 -36 Q -24 -56 -42 -58 Q -42 -40 -22 -36 Z"].map((d, i) => (
        <path key={d} className={cx(s.fillTone, s.pop)} d={d} style={t(2.5 + i, 1.5)} />
      ))}
      <g transform="translate(38 -26)">
        <g className={s.fadeOut} style={t(4.4, 0.6)}>
          <path className={cx(s.fillTone, s.pop)} d="M 0 -22 Q 22 -14 18 6 Q 12 20 0 22 Q -12 20 -18 6 Q -22 -14 0 -22 Z" style={t(2.5, 1.5)} />
        </g>
        {[-1, 1].map((side) => (
          <path
            key={side}
            className={cx(s.fillTone, s.depart)}
            d={`M 0 -22 Q ${side * 22} -14 ${side * 18} 6 Q ${side * 12} 20 0 22 Z`}
            style={t(4.2, 4, { "--tx": `${side * 22}px`, "--rot": `${side * 30}deg`, "--e": "linear" })}
          />
        ))}
        <g className={s.pop} style={t(4.5, 2)}>
          {unit ? <Piece unit={unit} owner={owner} size={42} /> : null}
        </g>
      </g>
    </>
  );
}

/** Winnu Reclamation: the imperial sigil stamps Mecatol, the placed structures rise under a crown. */
function Reclamation({ owner }: GlyphProps) {
  const units = owner?.units ?? ["pd", "sd"];
  return (
    <>
      <Frame impact={2.5} />
      <path className={cx(s.stroke, s.stamp)} d={hex(62)} style={t(0.5, 2)} />
      <path className={cx(s.fillTone, s.rise)} d="M -30 -56 L -16 -38 L 0 -64 L 16 -38 L 30 -56 L 23 -24 L -23 -24 Z" style={t(3, 2)} />
      {units.map((unit, i) => (
        <g key={`${unit}-${i}`} transform={`translate(${unit === "pd" ? 36 : -36} 22)`}>
          <g className={s.rise} style={t(4 + i * 0.8, 2.5)}>
            <Piece unit={unit} owner={owner} size={42} />
          </g>
        </g>
      ))}
    </>
  );
}

/** Saar Deorbit Barrage: chunks of the asteroid field rain down onto the planet. */
function Deorbit() {
  return (
    <>
      <Frame impact={3.5} />
      {seq(4, (i) => (
        <g key={i} transform={`translate(${(i - 1.5) * 12} 0)`}>
          {/* Each rock breaks up where it hits: nothing stays on the unit count. */}
          <g className={s.fadeOut} style={t(3.4 + i * 0.5, 0.6)} data-part="rock">
            <path
              className={cx(s.body, s.fall)}
              d="M -9 -7 L 5 -13 L 15 -3 L 7 11 L -6 9 L -13 0 Z"
              style={t(1 + i * 0.5, 2.5, { "--tx": `${(i - 1.5) * 34}px`, "--ty": "-160px" })}
            />
          </g>
          {[-1, 1].map((side) => (
            <path
              key={side}
              className={cx(s.body, s.depart)}
              d="M -5 -3 L 3 -6 L 6 2 L -2 5 Z"
              style={t(3.5 + i * 0.5, 4, { "--tx": `${side * 30 + (i - 1.5) * 18}px`, "--ty": `${-34 + i * 7}px`, "--rot": `${side * 160}deg` })}
            />
          ))}
        </g>
      ))}
      <circle className={cx(s.fillHot, s.flash)} r={24} style={t(3.5, 2)} />
      {/* The barrage keeps burning round the planet, not on it. */}
      <g className={s.fadeIn} style={t(4, 1.5)}>
        <circle className={s.stroke} r={35} strokeDasharray="13 7 4 9" />
      </g>
      {seq(2, (i) => (
        <ellipse key={i} className={cx(s.stroke, s.ring)} rx={46} ry={16} style={t(3.5 + i * 0.5, 3)} />
      ))}
    </>
  );
}

/** Hacan Production Biomes: golden stalks grow, coins fountain up over the home system. */
function Biomes() {
  return (
    <>
      <Frame impact={2} />
      {[-18, 0, 18].map((x, i) => (
        <path key={x} className={cx(s.stroke, s.draw)} d={`M ${x} 36 Q ${x + 8} 4 ${x} -20`} pathLength={100} style={t(i * 0.2, 2.5)} />
      ))}
      {seq(5, (i) => (
        <g key={i} transform={`translate(${(i - 2) * 6} -20)`}>
          <circle
            className={cx(s.fillTone, s.depart)}
            r={8}
            style={t(2 + i * 0.3, 4, { "--tx": `${(i - 2) * 26}px`, "--ty": "-62px" })}
          />
        </g>
      ))}
    </>
  );
}

type Pt = [number, number];
/** A point at radius `r` and angle `deg` (0 = +x, clockwise on screen). */
const polar = (r: number, deg: number): Pt => [r * Math.cos((deg * Math.PI) / 180), r * Math.sin((deg * Math.PI) / 180)];
const poly = (pts: Pt[]) => `M ${pts.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join(" L ")} Z`;
/** `pts` drawn toward their centroid by `f`. */
const shrink = (pts: Pt[], f: number): Pt[] => {
  const [mx, my] = pts.reduce(([sx, sy], [x, y]) => [sx + x / pts.length, sy + y / pts.length], [0, 0]);
  return pts.map(([x, y]) => [mx + (x - mx) * f, my + (y - my) * f]);
};

/** The Peace Accords shell: twelve marginal scutes in a ring round the planet (inner, outer radius). */
export const PEACE_SHELL = { inner: 43, outer: 54, scutes: 12 };
/** Leaflet pairs along each garden frond, the base pair first. */
export const PEACE_PINNAE = 8;

/**
 * The garden fern fronds: where each leaves the shell rim (`from`, deg), how far it arches out
 * (`p1`, `p2`: control and tip of its stem) and its size. Unequal on purpose - a pair of matching
 * branches would read as a laurel wreath, the symbol T-0043 removed.
 */
const PEACE_FRONDS: { from: number; p1: Pt; p2: Pt; size: number }[] = [
  { from: 196, p1: [-102, -40], p2: [-94, 10], size: 0.9 },
  { from: 336, p1: [90, -50], p2: [92, -10], size: 0.75 },
  { from: 250, p1: [-30, -90], p2: [4, -84], size: 0.55 },
];

/** One marginal scute `k` of the ring: a plate between the inner and outer radius, bulged at the rim. */
const peaceScute = (k: number): Pt[] => {
  const a = (360 / PEACE_SHELL.scutes) * k;
  const b = a + 360 / PEACE_SHELL.scutes;
  return [
    polar(PEACE_SHELL.inner, a),
    polar(PEACE_SHELL.outer, a),
    polar(PEACE_SHELL.outer + 3, (a + b) / 2),
    polar(PEACE_SHELL.outer, b),
    polar(PEACE_SHELL.inner, b),
  ];
};

/**
 * One fern frond from under the shell rim: an arching stem that droops at the end and still curls
 * into a fiddlehead at its tip, with narrow leaflets standing out almost square from it on both
 * sides, longest at the base.
 */
function peaceFrond({ from, p1, p2, size }: (typeof PEACE_FRONDS)[number]) {
  const p0 = polar(PEACE_SHELL.outer - 4, from);
  const at = (u: number): Pt => [
    (1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u ** 2 * p2[0],
    (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u ** 2 * p2[1],
  ];
  const tangent = (u: number): Pt => {
    const dx = 2 * (1 - u) * (p1[0] - p0[0]) + 2 * u * (p2[0] - p1[0]);
    const dy = 2 * (1 - u) * (p1[1] - p0[1]) + 2 * u * (p2[1] - p1[1]);
    const len = Math.hypot(dx, dy) || 1;
    return [dx / len, dy / len];
  };
  // The fiddlehead: the stem keeps turning the way it bends and winds in by 3/4 of a turn.
  const [d0, d1] = [tangent(0.7), tangent(1)];
  const turn = Math.sign(d0[0] * d1[1] - d0[1] * d1[0]) || 1;
  const r = 7 * size;
  const n: Pt = turn > 0 ? [-d1[1], d1[0]] : [d1[1], -d1[0]];
  const centre: Pt = [p2[0] + n[0] * r, p2[1] + n[1] * r];
  const a0 = Math.atan2(p2[1] - centre[1], p2[0] - centre[0]);
  const curl = seq(10, (i) => {
    const k = (i + 1) / 10;
    const a = a0 + turn * k * 1.5 * Math.PI;
    const rk = r * (1 - 0.55 * k);
    return `L ${(centre[0] + Math.cos(a) * rk).toFixed(1)} ${(centre[1] + Math.sin(a) * rk).toFixed(1)}`;
  }).join(" ");
  const pt = (p: Pt) => `${p[0].toFixed(1)} ${p[1].toFixed(1)}`;
  const stem = `M ${pt(p0)} Q ${pt(p1)} ${pt(p2)} ${curl}`;
  const pinnae = seq(PEACE_PINNAE, (j) => {
    const u = 0.16 + (j * 0.74) / PEACE_PINNAE;
    const [x, y] = at(u);
    const [dx, dy] = tangent(u);
    // Each leaflet stands out nearly square to the stem, leaning a little towards the tip.
    return { x, y, angle: (Math.atan2(dy, dx) * 180) / Math.PI, length: (20 - j * 1.9) * size };
  });
  return { stem, pinnae };
}

/**
 * Xxcha Peace Accords (gain an empty planet next to yours, `abilities/base.json:240`): the planet is
 * taken into the kingdom's shell and its garden. The Xxcha are shelled reptiles and gardeners
 * (`factions/base.json:938`; "Let us walk through the gardens", `factionLore.ts:1391`; the leafy
 * forests and flower gardens of Archon Ren, `factionLore.ts:1423`), and the charter is signed, not
 * fought (`cardLore.ts:497`). Two halves of a carapace rim of marginal scutes slide in slowly from
 * the sides and close round the planet - its middle stays free for the unit count - then three
 * unequal fern fronds unfurl from under the rim, leaflet pair by pair, their tips still curled. No
 * olive branch or wreath (T-0043), no pop.
 */
function PeaceSeal() {
  const half = (left: boolean) =>
    seq(PEACE_SHELL.scutes, (k) => k).filter((k) => {
      const mid = (360 / PEACE_SHELL.scutes) * (k + 0.5);
      return left === (mid > 90 && mid < 270);
    });
  return (
    <>
      <Frame impact={5} r={PEACE_SHELL.outer} />
      {PEACE_FRONDS.map((frond, f) => {
        const { stem, pinnae } = peaceFrond(frond);
        const start = 5.2 + f * 0.5;
        return (
          <g key={f} data-part="frond">
            <path className={cx(s.stroke, s.draw)} d={stem} pathLength={100} style={t(start, 3.2, { "--e": "var(--e-io)" })} />
            {pinnae.map(({ x, y, angle, length }, j) =>
              ([-1, 1] as const).map((side) => (
                <g key={`${j}${side}`} transform={`translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${(angle + side * 72).toFixed(1)})`}>
                  <path
                    className={cx(s.fillSoft, s.rise)}
                    data-part="leaflet"
                    d={`M 0 0 Q ${(length * 0.45).toFixed(1)} ${(-length * 0.13).toFixed(1)} ${length.toFixed(1)} 0 Q ${(length * 0.45).toFixed(1)} ${(length * 0.13).toFixed(1)} 0 0 Z`}
                    style={t(start + 0.4 + j * 0.4, 2, { "--ty": "0px", "--origin": "left center" })}
                  />
                </g>
              )),
            )}
          </g>
        );
      })}
      {([true, false] as const).map((left) => (
        <g
          key={String(left)}
          className={s.arrive}
          data-part="shell"
          style={t(0.6, 4.4, { "--tx": `${left ? -70 : 70}px`, "--e": "var(--e-io)" })}
        >
          {/* Dimmer than the planet and the pieces under it (tone rule, docs/ANIMATIONS.md). */}
          {half(left).map((k) => (
            <g key={k} opacity={0.8}>
              <path className={s.fillSoft} d={poly(peaceScute(k))} />
              {/* A growth ring inside each plate, as on the hero's shell (Xxekir Grom). */}
              <path className={s.fillSoft} d={poly(shrink(peaceScute(k), 0.5))} />
            </g>
          ))}
        </g>
      ))}
      {/* Where the halves meet: the seams, drawn once and gone. */}
      {[-90, 90].map((deg) => {
        const seam = [polar(PEACE_SHELL.inner, deg), polar(PEACE_SHELL.outer, deg)]
          .map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`)
          .join(" L ");
        return (
          <path key={deg} className={cx(s.strokeHot, s.drawOut)} data-part="seam" d={`M ${seam}`} pathLength={100} style={t(5, 2.5)} />
        );
      })}
    </>
  );
}

/** Keleres Artemiris: the Tribunii seal flashes on the system, two influence chips fly away. */
function Toll() {
  return (
    <>
      <Frame impact={2} />
      {/* The seal flashes and is gone: the unit count of the system stands under it. */}
      <g className={s.fadeOut} style={t(4.4, 1.6)} data-part="seal">
        {seq(3, (i) => (
          <circle key={i} className={cx(s.stroke, s.pop)} r={22 + i * 10} style={t(i * 0.3, 2)} />
        ))}
        <path className={cx(s.fillTone, s.pop)} d="M 0 -20 L 6 -4 L 18 10 L 0 6 L -18 10 L -6 -4 Z" style={t(1, 2)} />
      </g>
      {seq(2, (i) => (
        <g key={i} transform={`translate(${-8 + i * 16} 0)`}>
          <path className={cx(s.body, s.depart)} d={hex(8)} style={t(4 + i * 0.4, 3, { "--tx": "84px", "--ty": "-46px" })} />
        </g>
      ))}
    </>
  );
}

/** Firmament plot: a face-down plot card slides in under a shadow, a control token is pinned. */
function Plot() {
  return (
    <>
      <Frame impact={5.5} />
      {/* Beside the middle of the system, where the unit count stands. */}
      <g transform="translate(52 -20)" data-part="plot">
        <ellipse className={cx(s.shade, s.fadeIn)} rx={34} ry={38} style={t(0, 2)} />
        <g className={s.arrive} style={t(0.5, 3, { "--ty": "40px" })}>
          <g className={s.body}>
            <Card />
          </g>
          <path className={s.strokeDash} d="M -9 -13 L 9 13 M 9 -13 L -9 13" />
        </g>
        <g className={s.fall} style={t(4, 1.5, { "--ty": "-70px" })}>
          <circle className={s.fillTone} cy={-22} r={9} />
        </g>
      </g>
    </>
  );
}

/**
 * The Watcher's wing, drawn from its shoulder at (0, 0) and spread along +x: the arm to the wrist,
 * four finger bones and the leathery membrane between them with a scalloped trailing edge - the
 * same anatomy as Conservator Procyon's wing on the board (`layers/EmpyreanFxMarks.tsx`, `WING`).
 * `card` = the point of the membrane that comes to rest over the played card.
 */
export const WATCHER_WING = {
  wrist: [62, -14] as Pt,
  tips: [[166, 4], [150, 54], [110, 84], [52, 72]] as Pt[],
  card: [100, 36] as Pt,
  /** How far the wing turns round its shoulder as it closes (deg). */
  sweep: 48,
};
/** The played card crumbles in this many flakes (columns x rows of its face). */
export const WATCHER_FLAKES = { cols: 3, rows: 4 };

const watcherMembrane = (() => {
  const { wrist, tips } = WATCHER_WING;
  const [a, b, c, d] = tips;
  const p = ([x, y]: Pt) => `${x} ${y}`;
  return `M 0 0 L ${p(wrist)} L ${p(a)} Q 138 26 ${p(b)} Q 120 58 ${p(c)} Q 78 64 ${p(d)} Q 18 48 0 24 Z`;
})();
const watcherBones = (() => {
  const { wrist, tips } = WATCHER_WING;
  const bone = ([x, y]: Pt) => {
    const len = Math.hypot(x - wrist[0], y - wrist[1]) || 1;
    const qx = (wrist[0] + x) / 2 + ((y - wrist[1]) / len) * 6;
    const qy = (wrist[1] + y) / 2 - ((x - wrist[0]) / len) * 6;
    return `M ${wrist[0]} ${wrist[1]} Q ${qx.toFixed(1)} ${qy.toFixed(1)} ${x} ${y}`;
  };
  return `M 0 0 Q 32 -12 ${wrist[0]} ${wrist[1]} ${tips.map(bone).join(" ")}`;
})();

/**
 * Empyrean Watcher (remove this mech to cancel an action card, `units/pok.json:232`; "Watchers sense
 * an incoming ambush and dismantle rival contingencies before the first shot is fired",
 * `cardLore.ts:676`). The Empyrean are faceless and spread "great leathery wings"
 * (`factionLore.ts:695`), their ships are black-winged (`factionLore.ts:715`): no eye (T-0043).
 * The played card stands face up; the mech's black wing closes over it slowly round its shoulder,
 * the card crumbles into dust under it, then the wing dissolves with the mech it belongs to (the
 * mech is spent). No halo, ring or hot light: a quiet, dark answer.
 */
function Watcher({ owner }: GlyphProps) {
  const { card, sweep } = WATCHER_WING;
  // The mech stands left of the middle, the card above it: the wing rises up-left, then closes
  // clockwise over the card and never over the unit count in the middle of the planet.
  const shoulder: Pt = [-60, -6];
  const cardAt: Pt = [0, -40];
  const { cols, rows } = WATCHER_FLAKES;
  const [w, h] = [30 / cols, 42 / rows];
  const reach = Math.hypot(...WATCHER_WING.tips[0]) + 8;
  // The wing is drawn open; it closes by `sweep` and its resting point lands on the card.
  const closed = Math.atan2(cardAt[1] - shoulder[1], cardAt[0] - shoulder[0]) - Math.atan2(card[1], card[0]);
  const open = (closed * 180) / Math.PI - sweep;
  const scale = Math.hypot(cardAt[0] - shoulder[0], cardAt[1] - shoulder[1]) / Math.hypot(...card);
  return (
    <>
      {/* The played card, face up: the rival's own card, cancelled. */}
      <g transform={`translate(${cardAt[0]} ${cardAt[1]})`} data-part="card">
        <g className={s.fadeOut} style={t(5, 0.9)}>
          <g className={s.fadeIn} style={t(0, 1.2)}>
            <g className={s.body}>
              <Card />
            </g>
            {/* Face up: an art window and two lines of text, unlike a face-down back. */}
            <rect className={s.fillSoft} x={-10} y={-16} width={20} height={14} rx={1.5} />
            <path className={s.fillSoft} d="M -9 4 L 9 4 M -9 10 L 5 10" />
          </g>
        </g>
        {seq(cols * rows, (k) => {
          const [c, r] = [k % cols, Math.floor(k / cols)];
          const [x, y] = [-15 + c * w, -21 + r * h];
          // The side under the wing tip goes first; dust drifts away from the shoulder, and down.
          const lag = 5 + c * 0.35 + r * 0.15;
          return (
            <g key={k} transform={`translate(${(x + w / 2).toFixed(1)} ${(y + h / 2).toFixed(1)})`}>
              <rect
                className={cx(s.fillSoft, s.depart)}
                data-part="dust"
                x={-w / 2 + 1}
                y={-h / 2 + 1}
                width={w - 2}
                height={h - 2}
                style={t(lag, 4.5, {
                  "--tx": `${(16 + c * 10 + ((k * 7) % 6)).toFixed(0)}px`,
                  "--ty": `${(-4 + r * 3 + ((k * 5) % 7)).toFixed(0)}px`,
                  "--rot": `${(k % 2 ? 1 : -1) * (20 + ((k * 13) % 25))}deg`,
                  "--e": "var(--e-io)",
                })}
              />
            </g>
          );
        })}
      </g>
      {/* The Watcher at the wing's shoulder: it leaves with the wing (removing it pays for the cancel). */}
      <g transform={`translate(${shoulder[0]} ${shoulder[1]})`} data-part="watcher">
        <g className={s.fadeOut} style={t(7.5, 3.5)}>
          <g className={s.fadeIn} style={t(0.3, 1.5)}>
            <g transform={`rotate(${open.toFixed(1)}) scale(${scale.toFixed(3)})`}>
              <g
                className={s.breakOff}
                data-part="wing"
                style={t(1, 4.2, { "--rot": `${sweep}deg`, "--e": "var(--e-io)" })}
              >
                {/* An empty square centred on the shoulder: the wing turns round its own root. */}
                <rect x={-reach} y={-reach} width={reach * 2} height={reach * 2} fill="none" stroke="none" />
                {/* Black, as the Empyrean's wings are; only a dim edge and the bones in the tone. */}
                <path className={s.shadeTight} d={watcherMembrane} />
                <g opacity={0.55}>
                  <path className={s.fillSoft} d={watcherMembrane} />
                  <path className={s.stroke} d={watcherBones} />
                </g>
              </g>
            </g>
          </g>
          <Piece unit="mf" owner={owner} size={32} />
        </g>
      </g>
    </>
  );
}

/** Last Bastion Liberate: a rally flag is planted; the placed infantry drops in, none when only readied. */
function Liberate({ owner }: GlyphProps) {
  const unit = (owner?.units ?? ["gf"])[0];
  return (
    <>
      <Frame impact={4} />
      <path className={cx(s.strokeBold, s.draw)} d="M -32 40 L -32 -56" pathLength={100} style={t(0.3, 2)} />
      <path className={cx(s.fillTone, s.pop)} d="M -29 -56 L 24 -50 L 12 -38 L 24 -24 L -29 -24 Z" style={t(1.6, 2, { "--origin": "left center" })} />
      <g transform="translate(36 4)">
        <ellipse className={cx(s.stroke, s.ring)} cy={18} rx={24} ry={8} style={t(5.2, 3)} />
        <g className={s.fall} style={t(3.2, 2, { "--ty": "-90px" })}>
          {unit ? <Piece unit={unit} owner={owner} size={42} /> : null}
        </g>
      </g>
    </>
  );
}

/**
 * The hand Mageon Implants fans out of the shadow: a stylised hand of three face-down cards (the
 * note does not carry the victim's hand size), and the one card the card text takes.
 */
export const MAGEON_HAND = 3;

/** A face-down action card: the dark back with a thin inner border, never its face (RULES.md 64.1). */
function CardBack() {
  return (
    <>
      <g className={s.body}>
        <Card />
      </g>
      <rect className={s.fillSoft} x={-9} y={-15} width={18} height={30} rx={2} />
    </>
  );
}

/**
 * Yssaril Mageon Implants (look at a rival's action cards and take 1, `technologies/pok.json:720`):
 * the implant is a sliver of wetware under an aide's collar that copies every dispatch to a
 * Yssaril slate (`cardLore.ts:367`); the Guild of Spies works unseen (`factions/base.json:1067`).
 * Over the victim's home a pool of shadow gathers, the rival's hand slides out of it face-down as a
 * fan, one card peels away and leaves, the rest sink back into the dark. No claw (T-0043), no shared
 * halo or ring: a spy's work makes no light. Everything leaves the unit count before the end.
 */
function Mageon() {
  const taken = Math.floor(MAGEON_HAND / 2);
  const fan = seq(MAGEON_HAND, (i) => {
    const k = i - (MAGEON_HAND - 1) / 2;
    return { i, x: k * 26, y: -6 + Math.abs(k) * 6, angle: k * 15 };
  });
  // The card taken is drawn last: it lies on top of the fan as it peels away.
  const order = [...fan.filter(({ i }) => i !== taken), fan[taken]];
  return (
    <>
      <g className={s.fadeOut} style={t(8, 3)} data-part="shadow">
        <ellipse className={cx(s.shade, s.fadeIn)} cy={22} rx={78} ry={36} style={t(0, 1.6)} />
      </g>
      {order.map(({ i, x, y, angle }) => {
        const peels = i === taken;
        return (
          <g key={i} transform={`translate(${x} ${y}) rotate(${angle})`} data-part={peels ? "taken" : "kept"}>
            <g className={s.fadeOut} style={peels ? t(9, 2.5) : t(6.4, 2)}>
              <g
                className={s.breakOff}
                style={
                  peels
                    ? t(4.6, 5.4, { "--tx": "40px", "--ty": "-72px", "--rot": "16deg", "--e": "var(--e-io)" })
                    : t(5.6, 2.8, { "--ty": "30px", "--e": "var(--e-in)" })
                }
              >
                <g className={s.arrive} style={t(0.8 + i * 0.35, 3, { "--ty": "30px", "--e": "var(--e-io)" })}>
                  <CardBack />
                </g>
              </g>
            </g>
          </g>
        );
      })}
      {/* The near lip of the shadow lies over the foot of the hand: the cards come out of the dark. */}
      <g className={s.fadeOut} style={t(8, 3)} data-part="shadow">
        <ellipse className={cx(s.shadeTight, s.fadeIn)} cy={22} rx={60} ry={11} style={t(0, 1.2)} />
      </g>
    </>
  );
}

// ============================================================================ battle glyphs
// Drawn facing +x (the enemy). The battle layer mirrors them for the other side.

/** Ship sprites point up-left; turned by this fixed angle the bow is towards +x, like the fleet's. */
const TO_ENEMY = 135;

/** Pieces without a bow: ground units, structures and the war sun stand upright on both sides. */
const UPRIGHT = new Set(["gf", "mf", "pd", "sd", "ws"]);

/**
 * Angle of an ENEMY piece of a battle glyph: its bow is towards -x, like the fleet opposite in the
 * battle window (`.shipSprite` of `BattleOverlay.module.css`; the fighter's artwork points straight
 * up). `mirror` turns it round for the other side together with the glyph.
 */
const enemyHeading = (unit: string) => (UPRIGHT.has(unit) ? 0 : unit === "ff" ? -90 : TO_ENEMY - 180);

/** Asteroids the raiders hide behind: outline, crater line, place. */
const ROCKS = [
  { x: -128, y: -62, d: "M -44 -8 L -24 -36 L 14 -40 L 40 -16 L 44 16 L 18 38 L -20 36 L -42 18 Z", crater: "M -14 -16 L 2 -22 L 12 -10 M 4 14 L 18 8" },
  { x: -136, y: 54, d: "M -38 -20 L -8 -44 L 30 -30 L 46 2 L 30 34 L -6 44 L -40 24 Z", crater: "M -16 4 L -4 -10 L 12 -4 M 8 20 L 20 10" },
  { x: -92, y: -2, d: "M -18 -8 L -4 -20 L 16 -12 L 20 8 L 2 18 L -16 12 Z", crater: "M -4 0 L 6 -5" },
];

/**
 * Mentak Ambush: the raiders slip out from behind asteroids (raiders from cover, `base.json`) and
 * fire the first salvo. The card lets up to 2 cruisers or destroyers fire; the note's `units` are
 * the ships that really rolled (RULES.md 64.5), an old entry shows one of each.
 */
function Ambush({ owner }: GlyphProps) {
  const ships = (owner?.units ?? ["ca", "dd"]).slice(0, 2);
  return (
    <>
      <ellipse className={cx(s.shade, s.fadeIn)} cx={-110} rx={90} ry={130} style={t(0, 1.5)} />
      {ships.map((unit, i) => (
        <g key={i} transform={`translate(${-8 - i * 12} ${-48 + i * 96})`}>
          <g className={s.arrive} style={t(1 + i * 0.4, 3, { "--tx": "-120px" })}>
            <Piece unit={unit} owner={owner} size={88} heading={TO_ENEMY} />
          </g>
          {[-9, 9].map((y, k) => (
            <g key={y}>
              <path className={cx(s.strokeBold, s.drawOut)} d={`M 46 ${y} L 190 ${y}`} pathLength={100} style={t(4 + i * 0.8 + k * 0.4, 3.5)} />
              <path className={cx(s.strokeHot, s.drawOut)} d={`M 46 ${y} L 190 ${y}`} pathLength={100} style={t(4 + i * 0.8 + k * 0.4, 3.5)} />
            </g>
          ))}
          <circle className={cx(s.fillHot, s.flash)} cx={46} r={15} style={t(4 + i * 0.8, 2)} />
        </g>
      ))}
      {ROCKS.map(({ x, y, d, crater }) => (
        <g key={x} transform={`translate(${x} ${y})`}>
          <g className={s.rise} style={t(0, 1.5, { "--ty": "8px" })}>
            <path className={s.body} d={d} />
            <path className={s.strokeDash} d={crater} />
          </g>
        </g>
      ))}
    </>
  );
}

/** Munitions Reserves layout: the two trade goods, the shells' resting place, the breech block. */
export const MUNITIONS = { coinX: -92, lanes: [-30, 30], shellX: 28, breechX: 58 } as const;
/** One shell seen side-on, nose towards +x (the breech), around its own centre. */
const SHELL = "M -20 -8 L 8 -8 Q 20 -8 23 0 Q 20 8 8 8 L -20 8 Z";

/**
 * Letnev Munitions Reserves (T-0136). Source: the card (spend 2 trade goods to re-roll dice,
 * `abilities/base.json:102`) and its flavour (`cardLore.ts` "munitions": "Break open the reserve
 * lockers and double the plasma charge ... The Baron pays for dead cruisers, not full magazines").
 * Two trade-good coins press flat, each becomes a shell that slides heavily into the breech and
 * settles; the charge glows at its base. Exactly two coins and two shells - the cost is always 2.
 * No ejected casings (a generic gun icon, `docs/ANIMATIONS_LORE.md`), no dice: the real dice are
 * re-rolled on the stage.
 */
function Munitions() {
  const { coinX, lanes, shellX, breechX } = MUNITIONS;
  return (
    <>
      {lanes.map((y, i) => (
        <g key={y} transform={`translate(${coinX} ${y})`} data-part="coin">
          <g className={s.arrive} style={t(0.2 + i * 0.3, 2, { "--ty": "-22px", "--e": "var(--e-io)" })}>
            <g className={s.wither} style={t(3 + i * 0.4, 1.8, { "--sx": 0.25, "--sy": 1, "--e": "var(--e-in)" })}>
              <circle className={s.body} r={15} />
              <circle className={s.stroke} r={8} />
            </g>
          </g>
        </g>
      ))}
      {lanes.map((y, i) => (
        <g key={y} transform={`translate(${shellX} ${y})`} data-part="shell">
          <g
            className={s.arrive}
            style={t(3.8 + i * 0.4, 3.6, { "--tx": `${coinX - shellX}px`, "--e": "var(--e-io)" })}
          >
            <path className={s.body} d={SHELL} />
            <path className={s.stroke} d="M -8 -8 L -8 8" />
            <rect className={cx(s.fillHot, s.fadeIn)} x={-20} y={-5} width={4} height={10} rx={1.5} style={t(7.8 + i * 0.3, 1.4)} />
          </g>
        </g>
      ))}
      <g transform={`translate(${breechX} 0)`} data-part="breech">
        <g className={s.fadeIn} style={t(0.4, 1.6)}>
          <g className={s.breakOff} style={t(7.6, 1.6, { "--tx": "5px", "--e": "var(--e-io)" })}>
            <rect className={s.body} x={-18} y={-58} width={42} height={116} rx={5} />
            {lanes.map((y) => (
              <path key={y} className={s.strokeDash} d={`M -18 ${y - 11} L 10 ${y - 11} M -18 ${y + 11} L 10 ${y + 11}`} />
            ))}
          </g>
        </g>
        <path
          className={cx(s.strokeHot, s.drawOut)}
          d="M -13 -52 L -13 52"
          pathLength={100}
          style={t(7.8, 2.6)}
          data-part="seal"
        />
      </g>
    </>
  );
}

/**
 * Sardakk Exotrireme II: the ram - claws rake the enemy line and the ships crumple. The note's
 * `lost` names the ships really destroyed (RULES.md 64.5), dragged in the victim's colour where
 * the plain silhouette stood; an old entry without the field keeps the silhouette.
 */
function Exotrireme({ rival }: GlyphProps) {
  const ships = (rival?.units ?? []).slice(0, 2);
  return (
    <>
      <Frame impact={4} />
      {seq(3, (i) => (
        <path
          key={i}
          className={cx(s.strokeBold, s.drawOut)}
          d={`M ${-60 + i * 30} -90 Q ${40 + i * 30} 0 ${-50 + i * 30} 90`}
          pathLength={100}
          style={t(1 + i * 0.3, 2.5)}
        />
      ))}
      {[-34, 34].map((y, i) => (
        <g key={y} transform={`translate(70 ${y})`}>
          {ships[i] ? (
            <g className={s.wither} style={t(4 + i * 0.3, 3, { "--sx": 0.5, "--sy": 0.8 })}>
              <Piece unit={ships[i]} owner={rival} size={40} heading={enemyHeading(ships[i])} />
            </g>
          ) : (
            <path className={cx(s.body, s.wither)} d={SHIP} style={t(4 + i * 0.3, 3, { "--sx": 0.5, "--sy": 0.8 })} />
          )}
        </g>
      ))}
      <circle className={cx(s.fillHot, s.flash)} cx={70} r={26} style={t(4, 2)} />
    </>
  );
}

/**
 * Hylarim layout: the flagship's centre and sprite box, the die on its hull, the bow dish (its
 * focus is where the lance leaves - on the hull), the point where the shaft splits, the prong tips.
 * The tines bend out and run parallel (a trident, not an arrowhead) and stop short of the enemy
 * line across the gap (the glyph is drawn at 1x over the owner's panel; overflow is visible).
 */
export const HYLARIM = {
  hull: { x: -44, y: 0, size: 96 },
  die: { x: -52, y: 2, size: 24 },
  dish: { x: -6 },
  fork: { x: 150, y: 0 },
  bend: 34,
  tips: [
    { x: 320, y: -26 },
    { x: 336, y: 0 },
    { x: 320, y: 26 },
  ],
} as const;

/**
 * Jol-Nar J.N.S. Hylarim (T-0136). Source: the card (each natural 9 or 10 on this ship's combat
 * roll produces 2 extra hits, `units/pok.json:319`) and its flavour (`cardLore.ts`
 * "jolnar_flagship": "Route auxiliary reactor draw straight into the experimental arrays ... one
 * clean strike will shear both dreadnoughts"). The die burns on the flagship's hull, the charge
 * runs along the hull into the bow dish, and the dish discharges ONE lance that splits into three
 * prongs - the hit and its two extra hits. The lance leaves from the dish on the own hull (T-0169).
 */
function Hylarim({ owner }: GlyphProps) {
  const { hull, die, dish, fork, bend, tips } = HYLARIM;
  const from = dish.x + 2;
  return (
    <>
      <Frame impact={5.4} r={26} />
      <g transform={`translate(${hull.x} ${hull.y})`} data-part="hull">
        <g className={s.fadeOut} style={t(10, 2)}>
          <g className={s.fadeIn} style={t(0, 1.5)}>
            <Piece unit="fs" owner={owner} size={hull.size} heading={TO_ENEMY} />
          </g>
        </g>
      </g>
      <g className={s.fadeOut} style={t(9.4, 2)}>
        <g transform={`translate(${die.x} ${die.y})`} data-part="die">
          <circle className={cx(s.halo, s.bloom)} r={die.size} style={t(1.4, 5, { "--o": 1 })} />
          <g className={cx(s.body, s.fadeIn)} style={t(0.6, 1.4)}>
            <Die x={0} y={0} size={die.size} />
          </g>
          <rect
            className={cx(s.strokeHot, s.draw)}
            x={-die.size / 2}
            y={-die.size / 2}
            width={die.size}
            height={die.size}
            rx={die.size * 0.2}
            pathLength={100}
            style={t(1.4, 2)}
          />
        </g>
        <path
          className={cx(s.strokeHot, s.draw)}
          d={`M ${die.x + die.size / 2} ${die.y} L ${dish.x - 10} 0`}
          pathLength={100}
          style={t(3.4, 1.6)}
          data-part="conduit"
        />
        <path
          className={cx(s.strokeBold, s.draw)}
          d={`M ${dish.x} -18 Q ${dish.x - 14} 0 ${dish.x} 18`}
          pathLength={100}
          style={t(2.4, 2)}
          data-part="dish"
        />
        <circle className={cx(s.fillHot, s.fadeIn)} cx={from} r={4} style={t(4.6, 0.8)} />
      </g>
      <g data-part="lance">
        <g data-part="shaft">
          {[s.strokeBold, s.strokeHot].map((look) => (
            <path
              key={look}
              className={cx(look, s.drawOut)}
              d={`M ${from} 0 L ${fork.x} ${fork.y}`}
              pathLength={100}
              style={t(5.4, 3.4)}
            />
          ))}
        </g>
        {tips.map((tip, k) => (
          <g key={k} data-part="prong">
            {[s.stroke, s.strokeHot].map((look) => (
              <path
                key={look}
                className={cx(look, s.drawOut)}
                d={`M ${fork.x} ${fork.y} L ${fork.x + bend} ${tip.y} L ${tip.x} ${tip.y}`}
                pathLength={100}
                style={t(6.6 + k * 0.15, 3.2)}
              />
            ))}
          </g>
        ))}
      </g>
    </>
  );
}

/**
 * Nekro Technological Singularity: the wreck dissolves into a data stream, a tech chip glitches
 * in. The note's `lost` names the unit really destroyed (RULES.md 64.5) - its sprite is drawn in
 * the victim's colour; an old entry without the field keeps the plain silhouette.
 */
function Singularity({ rival }: GlyphProps) {
  const ship = (rival?.units ?? [])[0];
  return (
    <>
      <Frame impact={5} />
      <g transform="translate(40 0)">
        {ship ? (
          <g className={s.wither} style={t(0.5, 4, { "--sx": 0.2, "--sy": 0.2 })}>
            <Piece unit={ship} owner={rival} size={40} heading={enemyHeading(ship)} />
          </g>
        ) : (
          <path className={cx(s.body, s.wither)} d={SHIP} style={t(0.5, 4, { "--sx": 0.2, "--sy": 0.2 })} />
        )}
      </g>
      {seq(7, (i) => (
        <g key={i} transform={`translate(40 ${(i - 3) * 6})`}>
          <rect
            className={cx(s.fillTone, s.depart)}
            width={5}
            height={5}
            style={t(1 + i * 0.2, 3.5, { "--tx": `${-90 - i * 6}px`, "--ty": `${-40 + (i % 3) * 10}px` })}
          />
        </g>
      ))}
      <g className={s.glitch} style={t(4.5, 2.5)}>
        <rect className={s.body} x={-72} y={-62} width={44} height={30} rx={5} />
      </g>
      <g className={s.fadeIn} style={t(5.5, 1.5)}>
        <rect className={s.body} x={-72} y={-62} width={44} height={30} rx={5} />
        <path className={s.strokeHot} d="M -64 -47 L -56 -47 L -52 -53 L -46 -41 L -42 -47 L -36 -47" />
      </g>
    </>
  );
}

/**
 * Cabal Devour: a maw opens instead of the explosion and swallows the destroyed ship. The note's
 * `lost` names the unit really swallowed (RULES.md 64.5) - its sprite is drawn in the victim's
 * colour; an old entry without the field keeps the plain silhouette.
 */
function DevourMaw({ rival }: GlyphProps) {
  const ship = (rival?.units ?? [])[0];
  return (
    <>
      <Frame impact={6} />
      <circle className={cx(s.halo, s.bloom)} cx={-20} r={70} style={t(0, 7, { "--o": 1 })} />
      <circle className={cx(s.body, s.pop)} cx={-20} r={30} style={t(0.5, 2)} />
      {seq(5, (i) => (
        <path
          key={i}
          className={cx(s.stroke, s.drawOut)}
          d={`M -20 0 C ${20 + i * 10} ${-50 + i * 25} ${50} ${-30 + i * 15} ${70} ${-24 + i * 12}`}
          pathLength={100}
          style={t(1 + i * 0.15, 3)}
        />
      ))}
      <g transform="translate(70 0)">
        {ship ? (
          <g className={s.swallow} style={t(3, 4, { "--tx": "-90px" })}>
            <Piece unit={ship} owner={rival} size={40} heading={enemyHeading(ship)} />
          </g>
        ) : (
          <path className={cx(s.fillTone, s.swallow)} d={SHIP} style={t(3, 4, { "--tx": "-90px" })} />
        )}
      </g>
    </>
  );
}

/** Where the Vortex maw opens and where the chosen unit stands, from the system centre. */
const VORTEX_MAW = { x: -46, y: -34 };
const VORTEX_UNIT = { x: 44, y: 30 };

/**
 * Three shear lines from the maw's rim to the unit, side by side: each kinks twice across the line
 * (a snap, not a curve) and they meet at both ends.
 */
const VORTEX_SHEAR = [-9, 0, 9].map((offset) => {
  const from = { x: VORTEX_MAW.x + 22, y: VORTEX_MAW.y + 15 };
  const to = { x: VORTEX_UNIT.x - 16, y: VORTEX_UNIT.y - 11 };
  const [dx, dy] = [to.x - from.x, to.y - from.y];
  const len = Math.hypot(dx, dy);
  const [nx, ny] = [-dy / len, dx / len];
  const at = (k: number, jag: number) =>
    `${(from.x + dx * k + nx * (offset + jag)).toFixed(1)} ${(from.y + dy * k + ny * (offset + jag)).toFixed(1)}`;
  return `M ${from.x} ${from.y} L ${at(0.38, 8)} L ${at(0.62, -8)} L ${to.x} ${to.y}`;
});

/**
 * Cabal Vortex (map, T-0147). Source: the card flavour (`cardLore.ts` "vtx"): "a localized gravity
 * shear snapped outward from Acheron's rift, seizing an unescorted frigate ... reeling the helpless
 * vessel straight into the Cabal's maw". A red maw with the emblem's eye ring opens beside the unit,
 * three shear lines snap out to it, and a GHOST of that unit is reeled in: the card captures a unit of
 * that type from the rival's reinforcements, so the piece on the board stays where it is. The unit is
 * the type the note names (`lost`, passed on as `owner.units`), drawn in the victim's colour; an old
 * entry without it keeps the plain ship silhouette.
 */
function Vortex({ owner, rival }: GlyphProps) {
  const unit = (owner?.units ?? [])[0];
  const pull = { "--tx": `${VORTEX_MAW.x - VORTEX_UNIT.x}px`, "--ty": `${VORTEX_MAW.y - VORTEX_UNIT.y}px` };
  return (
    <>
      <Frame impact={6} r={48} />
      <g transform={`translate(${VORTEX_MAW.x} ${VORTEX_MAW.y})`} data-part="maw">
        <circle className={cx(s.halo, s.bloom)} r={64} style={t(0, 9, { "--o": 1 })} />
        <g className={s.fadeOut} style={t(8.5, 2)}>
          <circle className={cx(s.body, s.pop)} r={26} style={t(0.4, 2)} />
          <circle className={cx(s.strokeHot, s.pop)} r={13} style={t(1, 2)} />
          <circle className={cx(s.fillHot, s.pop)} cx={9} cy={-9} r={4} style={t(1.4, 1.5)} />
          {seq(4, (i) => (
            <g key={i} transform={`rotate(${i * 90})`}>
              <path className={cx(s.stroke, s.spin)} d="M 0 -30 Q 22 -30 30 -10" style={t(0.6 + i * 0.15, 8, { "--rot": "-200deg", "--origin": "0px 30px" })} />
            </g>
          ))}
        </g>
        <circle className={cx(s.stroke, s.implode)} r={34} style={t(8, 2)} />
      </g>
      {VORTEX_SHEAR.map((d, i) => (
        <path
          key={i}
          className={cx(i === 1 ? s.strokeHot : s.stroke, s.drawOut)}
          d={d}
          pathLength={100}
          style={t(2 + i * 0.2, 3)}
        />
      ))}
      <g transform={`translate(${VORTEX_UNIT.x} ${VORTEX_UNIT.y})`} data-part="seized">
        <circle className={cx(s.stroke, s.ring)} r={22} style={t(3, 3, { "--s1": 1.4 })} />
        <g className={s.fadeIn} style={t(2.6, 1)}>
          {unit ? (
            <g className={s.swallow} style={t(4.4, 4, pull)}>
              <Piece unit={unit} owner={rival} size={unit === "ff" || unit === "gf" ? 32 : 42} ghost />
            </g>
          ) : (
            <path className={cx(s.fillTone, s.swallow)} d={SHIP} style={t(4.4, 4, pull)} />
          )}
        </g>
      </g>
    </>
  );
}

/** Nomad The Thundarian: time ripples inward, the dice fly back up, the round counter unwinds. */
function Rewind() {
  return (
    <>
      <Frame impact={6} r={70} />
      {seq(3, (i) => (
        <circle key={i} className={cx(s.stroke, s.implode)} r={90} style={t(i * 0.6, 4)} />
      ))}
      <path className={cx(s.strokeBold, s.draw)} d="M -32 -58 A 64 64 0 1 0 32 -58" pathLength={100} style={t(1, 3)} />
      <path className={cx(s.stroke, s.fadeIn)} d="M 32 -58 L 18 -70 M 32 -58 L 20 -44" style={t(3.5, 1)} />
      {seq(3, (i) => (
        <g key={i} className={s.depart} style={t(3 + i * 0.3, 4, { "--ty": "-110px", "--rot": "-220deg" })}>
          <g className={s.body}>
            <Die x={-46 + i * 46} y={74} size={26} />
          </g>
        </g>
      ))}
    </>
  );
}

/** The V the Shikrai fly in (`factionLore.ts`): the leader in front, two wings behind. */
const FLOCK = [
  { x: 26, y: 0 },
  { x: -22, y: -42 },
  { x: -22, y: 42 },
  { x: -70, y: -84 },
  { x: -70, y: 84 },
];

/** The two halves of the armour plate in front of the target, and the crack between them. */
const ARMOUR = [
  { side: -1, d: "M 92 -92 Q 124 -50 128 -8 L 120 4 L 152 -2 Q 148 -56 112 -100 Z" },
  { side: 1, d: "M 92 92 Q 124 50 128 14 L 120 4 L 152 -2 Q 148 56 112 100 Z" },
];

/**
 * Argent Raid Formation: the destroyers strafe as a flock in a V, after-images behind them like
 * feathers, and the spill-over of the barrage breaks the armour (SUSTAIN DAMAGE) of the target.
 */
function Raid({ owner }: GlyphProps) {
  return (
    <>
      {FLOCK.map(({ x, y }, i) => (
        <g key={i} transform={`translate(${x} ${y})`}>
          {[2, 1].map((k) => (
            <g key={k} transform={`translate(${-k * 30} 0)`}>
              <g className={s.depart} style={t(1 + (i + 1) * 0.15 + k * 0.4, 5, { "--tx": "26px", "--e": "linear" })}>
                <Piece unit="dd" owner={owner} size={52} heading={TO_ENEMY} ghost />
              </g>
            </g>
          ))}
          <g className={s.arrive} style={t(0.3 + ((i + 1) >> 1) * 0.4, 3, { "--tx": "-150px" })}>
            <Piece unit="dd" owner={owner} size={56} heading={TO_ENEMY} />
          </g>
          {i < 3 ? (
            <path
              className={cx(s.strokeHot, s.drawOut)}
              d={`M 30 0 L ${(112 - x).toFixed(0)} ${(y * -0.35).toFixed(0)}`}
              pathLength={100}
              style={t(3.4 + i * 0.3, 2.5)}
            />
          ) : null}
        </g>
      ))}
      {ARMOUR.map(({ side, d }) => (
        <g key={side} className={s.fadeIn} style={t(0.5, 1.5)} data-part="armour">
          <path
            className={cx(s.body, s.breakOff)}
            d={d}
            style={t(5, 3, { "--tx": "16px", "--ty": `${side * 14}px`, "--rot": `${side * 10}deg` })}
          />
        </g>
      ))}
      <circle className={cx(s.fillHot, s.flash)} cx={126} cy={2} r={26} style={t(4.6, 2.5)} />
      {[-64, -22, 24, 60].map((y, i) => (
        <path
          key={y}
          className={cx(s.strokeHot, s.draw)}
          d={`M 120 2 L ${128 + (i % 2) * 10} ${(y * 0.45).toFixed(0)} L ${122 + (i % 2) * 14} ${(y * 0.7).toFixed(0)} L 138 ${y}`}
          pathLength={100}
          style={t(4.6 + i * 0.2, 1.5)}
        />
      ))}
    </>
  );
}

/** Creuss Dimensional Splicer: a wormhole tear opens and spits a hit into the enemy fleet. */
function Splicer() {
  return (
    <>
      <Frame impact={4} />
      <ellipse className={cx(s.body, s.pop)} cx={-70} rx={22} ry={70} style={t(0, 2)} />
      {seq(2, (i) => (
        <ellipse key={i} className={cx(s.stroke, s.ring)} cx={-70} rx={16} ry={50} style={t(1 + i * 0.6, 3, { "--s1": 1.3 })} />
      ))}
      <path className={cx(s.strokeHot, s.drawOut)} d="M -46 0 L 130 0" pathLength={100} style={t(3, 2)} />
      <circle className={cx(s.fillHot, s.flash)} cx={130} r={16} style={t(4, 2)} />
    </>
  );
}

/** Avernus, seen edge-on through its own accretion disc. No invented origin for a move. */
function Avernus() {
  const id = useId();
  return (
    <g className={art.art}>
      <defs>
        <radialGradient id={id} cx=".68" cy=".72" r=".72">
          <stop stopColor="#fffde1" /><stop offset=".46" stopColor="#ffba40" />
          <stop offset=".84" stopColor="#f14012" /><stop offset="1" stopColor="#73101e" />
        </radialGradient>
        <clipPath id={`${id}orb`}><circle r="41" /></clipPath>
      </defs>
      <circle r="46" fill="#260715" className={s.fadeIn} style={t(0, 3)} />
      <g transform="rotate(-17)">
      <g transform="scale(1 .34)" fill="none" strokeLinecap="round">
        {seq(7, (i) => (
          <g key={i} transform={`rotate(${i * 51})`}>
            <path className={s.spin} style={t(i * .33, 9, { "--rot": "324deg" })}
              stroke={i % 2 ? "#ff6325" : "#ffd27a"} strokeWidth={2 + i % 4}
              d="M-94 -24C-75 -112 96 -87 78 8C67 66 -32 59 -36 2" />
          </g>
        ))}
      </g>
      <g className={art.planetFall}>
        <circle r="41" fill={`url(#${id})`} stroke="#ffb24c" strokeWidth="2" />
        <g clipPath={`url(#${id}orb)`}>
          <circle className={art.eclipse} r="45" fill="#250c21" />
          {seq(6, (i) => (
            <path key={i} className={s.drawOut} style={t(3 + i * .45, 5)}
              d={`M-45 ${-25 + i * 10}l24 7 11 -4 13 8 21 -3 25 8`} pathLength="100"
              fill="none" stroke="#ff8e31" strokeWidth={i % 2 + 1} />
          ))}
        </g>
      </g>
      <g className={art.hot} color="#ff6c14">
        <path className={s.draw} style={t(3, 5)} pathLength="100" d="M-92 0C-85 28 87 28 92 0" fill="none" stroke="#ffb056" strokeWidth="4" />
        <path className={s.draw} style={t(3.4, 5)} pathLength="100" d="M-87 5C-72 32 77 30 88 5" fill="none" stroke="#fff9cd" strokeWidth="2" />
        <path className={s.bloom} style={t(4.5, 5)} fill="white" d="M-98 17L21 14L34 -7L36 14L95 17L36 19L32 44L30 19Z" />
      </g>
      </g>
      <circle r="47" fill="none" stroke="#ffcd76" strokeWidth="3" className={s.ring} style={t(4.3, 4, {"--s1": 2.5})} />
      <g className={cx(art.legend, s.rise)} style={t(4.6, 2.5)}>
        <path d="M-86 48H86L75 86H-75Z" fill="#270e17" stroke="#f59d42" />
        <text y="65" letterSpacing="3">AVERNUS</text>
        <text y="80" fill="#ffcf83">Planet arrives</text>
      </g>
    </g>
  );
}

/** Leave the map visible inside the survey ring before the oceans flood the actual disc. */
function Terraces({ planet }: GlyphProps) {
  const id = useId();
  return (
    <g className={art.art}>
      <defs>
        <radialGradient id={id} cx=".28" cy=".26" r=".74">
          <stop stopColor="#d0ffdb" stopOpacity=".45" /><stop offset=".54" stopColor="#166399" stopOpacity="0" />
          <stop offset=".94" stopColor="#041739" stopOpacity=".92" /><stop offset="1" stopColor="#9bffff" />
        </radialGradient>
        <clipPath id={`${id}sea`}><circle r="58" /></clipPath>
      </defs>
      <circle className={s.draw} pathLength="100" style={t(0, 3)} r="61" stroke="#9affda" strokeWidth="3" fill="none" />
      {seq(6, (i) => (
        <g key={i} transform={`rotate(${i * 60})`}>
          <path className={s.arrive} style={t(.2, 3, {"--ty":"-35px","--e":"ease-in"})}
            fill="#14373c" stroke="#9affda" strokeWidth="2" d="M-22 -70L-7 -74L0 -66L7 -74L22 -70L0 -55Z" />
        </g>
      ))}
      <g clipPath={`url(#${id}sea)`}>
        <circle className={s.pop} style={t(3, 2.5)} r="58" fill="#0c8ab3" />
        <g className={s.rise} style={t(3.2, 3)} fill="#90db77" stroke="#d3ed97" strokeWidth="2">
          <path d="M-62 -18L-40 -46L-20 -50L-4 -46L-14 -36L-9 -26L-25 -22L-39 -8L-35 2L-46 -5Z" />
          <path d="M-36 5L-28 -3L-9 5L3 15L-11 23L-24 47L-27 21Z" />
          <path d="M1 -28L15 -40L44 -41L58 -20L37 -9L32 -2L26 -13L17 -8L28 1L41 6L23 30L15 25L14 12L3 6L5 -6L17 -15Z" />
        </g>
        <circle r="58" fill={`url(#${id})`} className={s.fadeIn} style={t(3, 2)} />
        {seq(4, (i) => <path key={i} d={`M-58 ${-40 + i * 22}q30 16 67 5t64 3`}
          fill="none" className={s.drawOut} stroke="#fff" strokeWidth="3" pathLength="100" style={t(4 + i * .4, 6)} />)}
      </g>
      <circle className={s.ring} style={t(3.2, 4)} r="60" fill="none" stroke="#a2ffe1" strokeWidth="4" />
      <g className={cx(art.legend, s.rise)} style={t(4.9, 2)}>
        <path d="M-100 40H100L90 86H-90Z" fill="#06242d" stroke="#87ffde" />
        <text y="58">{getPlanetData(planet ?? "")?.name} · Terraformed</text>
        <text y="77" fill="#abffcf">+1 res · +1 inf · All 3 traits</text>
      </g>
    </g>
  );
}

function Starlancer({ rival }: GlyphProps) {
  return (
    <g className={art.art}>
      <g className={art.buckle}>
        <path fill="#210f33" stroke="#c89253" strokeWidth="2" d="M-57 32L0 -64L57 32Z" />
        {rival && <image href={assetUrl(`/command_token/command_${getColorAlias(rival.color)}.png`)} x="-48" y="-55" width="96" height="87" />}
      </g>
      <g transform="rotate(32)">
        <g className={s.arrive} style={t(1, 4, { "--ty": "-115px", "--e": "ease-in" })}>
          <path fill="#45153e" stroke="#f8c679" strokeWidth="2" d="M-3 -88H3V-18L17 -33L10 -5L0 15L-10 -5L-17 -33L-3 -18Z" />
          <path fill="#fff3ba" d="M0 -46L6 -16L0 10L-6 -16Z" />
        </g>
        <path className={cx(s.draw, art.hot)} style={t(4.8, 1.8)} pathLength="100" stroke="#fff5c3" color="#ff752f" strokeWidth="4" fill="none" d="M0 9L-4 19L4 25L-2 44L3 55L0 89" />
      </g>
      {[-1, 1].map((side) => (
        <g key={side} transform={`scale(${side} 1)`}>
          <g className={s.arrive} style={t(5.2, 2.4, { "--tx": "-76px", "--e": "ease-in" })}>
            <path fill="#321535" stroke="#ffbf60" strokeWidth="2" d="M-6 -3L-62 -11L-79 -1L-62 10L-6 4Z" />
            <path fill="#fff2b0" d="M-4 0L-59 -6L-48 0L-59 5Z" />
          </g>
        </g>
      ))}
      <circle r="34" className={cx(s.ring, s.strokeHot)} style={t(7.5, 4, { "--s1": 2.3 })} />
    </g>
  );
}

function Gravleash({ owner }: GlyphProps) {
  return (
    <g className={art.art}>
      <circle r="40" fill="#160f1b" stroke="#fc7558" strokeWidth="2" className={s.fadeIn} style={t(0, 1.5)} />
      <path d="M-28 -27A39 39 0 0 1 36 15Q31 -27 -28 -27" fill="#ffb777" />
      {[50, 59, 68].map((r, i) => (
        <circle key={r} r={r} className={s.spin} style={t(i * .6, 10, { "--rot": `${125 + i * 62}deg` })}
          fill="none" stroke="#ff6052" strokeWidth={3 - i} strokeDasharray="37 4 2 6" />
      ))}
      <path pathLength="100" className={s.draw} style={t(0, 10, { "--e": "linear" })}
        fill="none" stroke="#ffc38b" strokeWidth="2"
        d="M-143 20C-82 -89 67 -81 57 -9C48 62 -47 77 -65 26C-85 -32 42 -37 154 -63" />
      <g className={art.slingshot}>
        <path d="M-78 0L-14 -7V7Z" fill="#ff5335" />
        <path d="M-55 0L-19 -3V3Z" fill="#fff2bb" />
        <Piece unit={owner?.units?.[0] ?? "ca"} owner={owner} size={75} heading={135} />
      </g>
    </g>
  );
}

function Devotion({ owner, rival }: GlyphProps) {
  const target = rival?.units?.[0];
  return (
    <g className={art.art} transform="rotate(-12)">
      <g transform="translate(104 0)">
        <g className={art.kick}>
          {target ? <Piece unit={target} owner={rival} size={110} heading={-45} /> : <path fill="#6b8190" d="M-43 0L35 -22L27 0L35 22Z" />}
        </g>
      </g>
      <g className={art.ram}>
        <g className={art.wake}>
          <path fill="#ff7434" d="M-175 0L-23 -10V10Z" />
          <path fill="#ffecb6" d="M-138 0L-20 -5V5Z" />
        </g>
        <Piece unit={owner?.units?.[0] ?? "dd"} owner={owner} size={75} heading={135} />
      </g>
      <g transform="translate(65 0)">
        <ellipse rx="25" ry="66" className={cx(s.ring, s.strokeHot)} style={t(6.7, 4.5)} />
        <path className={cx(s.flash, s.fillHot)} style={t(6.7, 3)} d="M0 -90L7 -9L34 0L8 6L0 91L-7 8L-57 0L-5 -7Z" />
        {seq(9, (i) => (
          <g key={i} transform={`rotate(${95 + i * 21})`}>
            <path className={s.depart} style={t(6.8 + i % 3 * .15, 4, { "--tx": `${58 + i % 4 * 13}px` })}
              fill="#ffc46e" d="M0 0L24 -2L29 1L12 3Z" />
          </g>
        ))}
      </g>
    </g>
  );
}

/** The two cockpit halves deploy as swept vanes before the Z-Grav jets ignite. */
function Eidolon({ owner }: GlyphProps) {
  const mech = (
    <g transform="scale(2.1)">
      <Piece unit="mf" owner={owner} size={46} />
    </g>
  );
  return (
    <g className={art.art}>
      <ellipse className={cx(s.shade, s.fadeIn)} cy={10} rx={90} ry={100} style={t(0, 1.5)} />
      {[-1, 1].map((side) => (
        <g key={side} transform={`scale(${side} 1)`}>
          <path className={s.depart} style={t(2.4, 7, { "--tx": "66px", "--ty": "35px" })} fill="#122636" stroke="#80c2be" strokeWidth="2" d="M0 64H32L47 42H86L63 79H0Z" />
        </g>
      ))}
      <g transform="translate(0 28)" data-part="ground" className={art.before}>
        <g className={s.wither} style={t(2, 1.4, { "--sx": 0.05, "--sy": 1 })}>
          {mech}
        </g>
      </g>
      <g transform="translate(0 -22)" data-part="space">
        <g className={s.arrive} style={t(3.4, 5, { "--ty": "50px", "--e": "cubic-bezier(.68,-.19,.25,1.32)" })}>
          {[-1, 1].map((side) => (
            <g key={side} transform={`scale(${side} 1)`}>
              <g className={art.foil}>
                <path fill="#123545" stroke="#77ffe4" strokeWidth="2" d="M16 -16L48 -38L55 -18L98 30L58 18L47 38L17 12Z" />
                <path fill="#39a4a8" d="M51 -13L87 23L52 7L42 18Z" />
                <path fill="#ffce72" d="M32 -8L46 -25L43 0L34 9Z" />
                <g className={s.flame} style={t(5, 2)}>
                  <path fill="#21aaff" className={art.hot} color="#27aaff" d="M38 26L56 25L55 52L46 120L40 52Z" />
                  <path fill="#e1ffff" d="M42 26H52L46 86Z" />
                </g>
              </g>
            </g>
          ))}
          <g className={s.flipIn} style={t(3.4, 1.4)}>
            {mech}
          </g>
        </g>
      </g>
    </g>
  );
}

/**
 * One Seraph, upright around its own centre: an angular helm, a broad armoured torso that tapers to a
 * point (it hovers, it does not stand), raised pauldrons and a mantle of ragged plates hanging from
 * them, and the eye of Apollo in the helm. Source: `factionLore.ts` "The Seraphs" - "a pair of
 * massive, hovering guardians of ragged metal" left by the Apollo weapon.
 */
const SERAPH = {
  hull: "M -6 -44 L 6 -44 L 9 -33 L 15 -27 L 11 10 L 0 44 L -11 10 L -15 -27 L -9 -33 Z",
  plates: [
    // Pauldrons, then the ragged mantle hanging from each.
    "M -15 -29 L -32 -23 L -29 -10 L -14 -14 Z",
    "M 15 -29 L 32 -23 L 29 -10 L 14 -14 Z",
    "M -29 -10 L -35 16 L -29 12 L -27 26 L -21 17 L -18 30 L -13 2 L -14 -14 Z",
    "M 29 -10 L 35 16 L 29 12 L 27 26 L 21 17 L 18 30 L 13 2 L 14 -14 Z",
  ],
  seam: "M 0 -24 L 0 26",
  eyeY: -37,
};
/** Where the two Seraphs hover (the owner's side of the glyph). */
const SERAPH_AT = [
  { x: -66, y: -42 },
  { x: -66, y: 42 },
];
/** Most destroyed pieces Lyra Keen's glyph draws (two columns at the enemy end). */
const APOLLO_MAX = 6;

/** Where destroyed piece `i` of `n` stands: two staggered columns at the enemy end. */
function apolloSpot(i: number, n: number) {
  return { x: 58 + (i % 2) * 26, y: n === 1 ? 0 : -62 + (124 * i) / (n - 1) };
}

/**
 * Last Bastion - Lyra Keen, Entity 4X41A "Apollo" (map and battle). When a galvanized unit dies the
 * two Seraphs (Helios and Hyperion, `factionLore.ts`) rise slowly out of the dark, their eyes light,
 * and a lance goes from one of them to every rival piece the dice destroyed; each one comes apart in
 * a few burning shards - "the remains of Nekro hulls whose atoms were undergoing a rapid and violent
 * disintegration" (`cardLore.ts` crisis). Replaces the phoenix (an Earth myth, T-0043).
 * The pieces are the note's `lost` in the victim's colour (`rival.units`; on the map they travel as
 * `owner.units`); `[]` = every die missed, the lances fall short; absent = an old entry, two plain
 * silhouettes.
 */
function Seraphs({ owner, rival, surface = "battle" }: GlyphProps) {
  const known = rival?.units ?? owner?.units;
  const pieces = (known ?? ["", ""]).slice(0, APOLLO_MAX);
  const lance = (i: number) => 3.6 + i * 0.45;
  return (
    <>
      <Frame impact={4.4} r={46} />
      {SERAPH_AT.map(({ x, y }, k) => (
        <g key={k} transform={`translate(${x} ${y})`} data-part="seraph">
          <ellipse className={cx(s.strokeDash, s.fadeIn)} cy={46} rx={16} ry={3.5} style={t(1.6 + k * 0.4, 2)} />
          <g className={s.rise} style={t(0.3 + k * 0.4, 3.2, { "--ty": "22px", "--e": "var(--e-io)" })}>
            {SERAPH.plates.map((d) => (
              <path key={d} className={s.body} d={d} />
            ))}
            <path className={s.body} d={SERAPH.hull} />
            <path className={s.strokeDash} d={SERAPH.seam} />
          </g>
          <ellipse className={cx(s.fillHot, s.fadeIn)} cy={SERAPH.eyeY} rx={4} ry={2} style={t(3 + k * 0.2, 0.8)} />
        </g>
      ))}
      {pieces.length === 0
        ? SERAPH_AT.map(({ x, y }, k) => (
            <path
              key={k}
              className={cx(s.strokeHot, s.drawOut)}
              d={`M ${x} ${y + SERAPH.eyeY} L ${x + 120} ${y * 0.6}`}
              pathLength={100}
              style={t(lance(k), 2)}
              data-part="miss"
            />
          ))
        : pieces.map((unit, i) => {
            const spot = apolloSpot(i, pieces.length);
            // The nearer Seraph fires, so the lances never cross.
            const from = SERAPH_AT[spot.y < 0 || (spot.y === 0 && i % 2 === 0) ? 0 : 1];
            const hit = lance(i) + 0.6;
            const path = `M ${from.x} ${from.y + SERAPH.eyeY} L ${spot.x} ${spot.y}`;
            return (
              <g key={i}>
                <path className={cx(s.stroke, s.drawOut)} d={path} pathLength={100} style={t(lance(i), 2)} />
                <path className={cx(s.strokeHot, s.drawOut)} d={path} pathLength={100} style={t(lance(i), 2)} />
                <g transform={`translate(${spot.x} ${spot.y})`} data-part="destroyed">
                  <g className={s.wither} style={t(hit, 2.6, { "--sx": 0.55, "--sy": 0.55 })}>
                    {unit ? (
                      <Piece
                        unit={unit}
                        owner={rival}
                        size={30}
                        heading={surface === "battle" ? enemyHeading(unit) : undefined}
                      />
                    ) : (
                      <path className={s.body} d={SHIP} />
                    )}
                  </g>
                  <circle className={cx(s.fillHot, s.flash)} r={9} style={t(hit, 1.6)} />
                  {seq(3, (k) => (
                    <rect
                      key={k}
                      className={cx(s.fillTone, s.depart)}
                      x={-2}
                      y={-2}
                      width={4}
                      height={4}
                      style={t(hit + 0.2, 2.6, {
                        "--tx": `${14 + k * 8}px`,
                        "--ty": `${(k - 1) * 16}px`,
                        "--rot": `${90 + k * 60}deg`,
                      })}
                    />
                  ))}
                </g>
              </g>
            );
          })}
    </>
  );
}

/** Most plate sets Ipswitch draws in one glyph. */
const SALVAGE_MAX = 4;
/** The three plates of one wreck, where each sits in the re-welded hull, and its offset at the far end. */
const SALVAGE_PLATES = [
  { d: "M -24 -14 L 6 -6 L 2 0 L -14 0 Z", dx: 6, ty: -14 },
  { d: "M -24 14 L 6 6 L 2 0 L -14 0 Z", dx: 6, ty: 14 },
  { d: "M 6 -6 L 24 0 L 6 6 L 2 0 Z", dx: -8, ty: 0 },
];
const CHAIN_FROM = -84;
/**
 * Where the chains bite. On the map inside +-90 (drawn 1.9x the chain stays inside the hex); in the
 * battle window (the glyph drawn 1.4x over the Mentak panel, which lets marks overflow) they cross
 * the gap to the enemy's front rank, where the wrecks are.
 */
export const SALVAGE_REACH = { map: 84, battle: 290 } as const;
/** Space between chain links. */
const LINK_STEP = 15.3;
/** Where the hauled plates are welded, on the Mentak end of their chain. */
const WELD_X = -26;

/**
 * Mentak - Ipswitch, Loose Cannon, Sleeper Cell (map and battle). At the start of the combat chains
 * pay out link by link from the Mentak side and flat clamps bite on the far end - the claim on
 * every wreck to come. For each ship really taken a wreck's three plates are hauled back along a
 * chain, welded at the seams in Mentak orange, and the ship of that type stands in the owner's
 * colour. Source: the card ("place 1 ship of that type from your reinforcements") and the mutiny
 * flavour (`cardLore.ts` mentakhero: "The ship is ours!"); no hooks (genre pirates, T-0043).
 * The taken types are the note's `lost` (`rival.units`; on the map `owner.units`); none = no ship
 * taken yet - the hero is used at combat START - so an empty berth waits between the chains.
 */
function Salvage({ owner, rival, surface = "battle" }: GlyphProps) {
  const taken = (rival?.units ?? owner?.units ?? []).slice(0, SALVAGE_MAX);
  const lanes = taken.length > 0 ? taken.map((_, k) => (k - (taken.length - 1) / 2) * 46) : [-34, 34];
  const reach = SALVAGE_REACH[surface];
  const links = Math.round((reach - CHAIN_FROM) / LINK_STEP) + 1;
  // The chain pays out over the same 2 beats however long it is.
  const linkBeat = 2 / links;
  return (
    <>
      <Frame impact={3.2} r={40} />
      {lanes.map((y, k) => (
        <g key={k} data-part="chain">
          {seq(links, (i) => {
            const x = CHAIN_FROM + ((reach - CHAIN_FROM) * i) / (links - 1);
            return (
              <g key={i} transform={`translate(${x.toFixed(1)} ${y})`}>
                <ellipse
                  className={cx(s.stroke, s.fadeIn)}
                  rx={7.5}
                  ry={i % 2 ? 1.6 : 4}
                  style={t(0.4 + k * 0.2 + i * linkBeat, 0.6)}
                />
              </g>
            );
          })}
          <g transform={`translate(${reach + 10} ${y})`} data-part="clamp">
            <path
              className={cx(s.body, s.fadeIn)}
              d="M -4 -13 L 6 -13 L 6 13 L -4 13 L -4 8 L 1 8 L 1 -8 L -4 -8 Z"
              style={t(2.4 + k * 0.2, 0.8)}
            />
            <circle className={cx(s.stroke, s.ring)} r={14} style={t(3 + k * 0.2, 2.5, { "--s1": 1.5 })} />
          </g>
        </g>
      ))}
      {taken.length === 0 ? (
        // On the map the berth leaves the middle (the unit count) after a moment.
        <g className={surface === "map" ? s.fadeOut : undefined} style={surface === "map" ? t(8, 1.5) : undefined}>
          <path
            className={cx(s.strokeDash, s.fadeIn)}
            d={`M ${WELD_X - 28} -18 L ${WELD_X - 34} -18 L ${WELD_X - 34} 18 L ${WELD_X - 28} 18 M ${WELD_X + 28} -18 L ${WELD_X + 34} -18 L ${WELD_X + 34} 18 L ${WELD_X + 28} 18`}
            style={t(4, 1.6)}
            data-part="berth"
          />
        </g>
      ) : (
        taken.map((unit, k) => {
          // A slow haul (3 beats), the weld once the last plate is in, then the ship stands.
          const at = 4 + k * 0.8;
          const weld = at + 3.5;
          return (
            <g key={k} transform={`translate(${WELD_X} ${lanes[k]})`} data-part="plates">
              <g className={s.fadeOut} style={t(weld + 0.4, 1)}>
                {SALVAGE_PLATES.map(({ d, dx, ty }, p) => (
                  <g
                    key={p}
                    className={s.arrive}
                    style={t(at + p * 0.25, 3, {
                      "--tx": `${reach - WELD_X + dx}px`,
                      "--ty": `${ty}px`,
                      "--e": "var(--e-io)",
                    })}
                  >
                    <path className={s.body} d={d} />
                  </g>
                ))}
                <path
                  className={cx(s.strokeHot, s.draw)}
                  d="M -14 0 L 2 0 L 6 -6 M 2 0 L 6 6"
                  pathLength={100}
                  style={t(weld, 0.8)}
                  data-part="weld"
                />
                <circle className={cx(s.fillHot, s.flash)} cx={2} r={7} style={t(weld, 1.2)} />
              </g>
              <g className={s.fadeIn} style={t(weld + 0.4, 1.4)} data-part="taken">
                <Piece unit={unit} owner={owner} size={40} heading={surface === "battle" ? TO_ENEMY : undefined} />
              </g>
            </g>
          );
        })
      )}
    </>
  );
}

/** Custodia Vigilia is an off-board card: build the headquarters above the
 * capital, not a second planet on the map. */
function Vigilia() {
  return (
    <g className={art.art}>
      <ellipse className={s.fadeIn} style={t(0, 2)} fill="#061326" stroke="#62ccff" cx="0" cy="24" rx="74" ry="30" />
      {seq(9, (i) => {
        const x = (i - 4) * 13;
        const height = 88 - Math.abs(4 - i) * 13 + (i % 2) * 10;
        return (
          <g key={i} transform={`translate(${x} ${22 + Math.abs(4 - i) * 2})`}>
            <g className={s.arrive} style={t(.4 + (4 - Math.abs(4 - i)) * .7, 3,
              {"--ty": "34px", "--e": "cubic-bezier(.2,.8,.2,1.22)"})}>
              <path d={`M-7 0V-${height}L0 -${height + 12}L7 -${height}V0Z`} fill="#162844" stroke="#aae1fa" strokeWidth="1.5" />
              <path d={`M-4 -1V-${height}L0 -${height + 5}V0Z`} fill="#568ebc" />
              <path d={`M3 -6V-${height - 5}`} stroke="#ffdb8d" strokeWidth="3" strokeDasharray="1 3" className={s.fadeIn} style={t(5 + i * .2, 1)} />
            </g>
          </g>
        );
      })}
      <path d="M-78 16L0 30L78 16L58 42L0 57L-58 42Z" className={s.stamp} style={t(4.4, 2.4)} fill="#142038" stroke="#bce9ff" />
      <ellipse className={s.ring} style={t(6, 4)} cy="22" rx="60" ry="24" fill="none" stroke="#c6f6ff" strokeWidth="3" />
      <g className={cx(s.rise, art.legend)} style={t(6, 2)}>
        <rect x="-80" y="34" width="160" height="34" rx="4" fill="#081727" stroke="#85d4ff" />
        <text y="48">Custodia Vigilia</text><text y="62" fill="#9dd8ff">Gained exhausted</text>
      </g>
    </g>
  );
}

function Recall({ owner }: GlyphProps) {
  return (
    <g className={art.art}>
      {[-1, 1].map((side) => (
        <g key={side} transform={`translate(${side * 37} 0)`}>
          <g className={cx(art.recall, art.before)} style={t(4.8, 5, {"--tx": `${side * 40}px`})}>
            <g className={s.arrive} style={t(0, 3, {"--tx":`${side * 31}px`, "--e":"ease-in"})}>
              <path fill="#210f33" stroke="#ffd076" strokeWidth="2" d="M-38 24L0 -40L38 24Z" />
              {owner && <image href={assetUrl(`/command_token/command_${getColorAlias(owner.color)}.png`)} x="-33" y="-38" width="66" height="63" />}
            </g>
          </g>
        </g>
      ))}
      <path d="M0 -68L7 -10L56 0L7 9L0 68L-7 9L-56 0L-7 -10Z" fill="#fff5c3" className={s.flash} style={t(3, 3)} />
      <circle r="55" className={cx(s.strokeHot, s.ring)} style={t(3, 5)} />
      <g className={cx(art.legend, s.rise)} style={t(5, 2.2)}>
        <rect x="-72" y="19" width="144" height="38" fill="#240d1f" stroke="#ffde90" />
        <text y="34">2 tokens returned</text><text y="50" fill="#ffdb8b">Turn ends</text>
      </g>
    </g>
  );
}

function Lazax({ owner }: GlyphProps) {
  return (
    <g className={art.art}>
      {[-1,1].map((side) => (
        <g key={side} transform={`translate(${side * 56} -12)`}>
          <g className={s.arrive} style={t(0, 4, {"--tx":`${side * 48}px`})}>
            <path transform={`scale(${side} 1)`} d="M-39 -68L12 -52L21 50L-12 64V-30Z" fill="#342150" stroke="#e0b9ff" strokeWidth="3" />
            <path transform={`scale(${side} 1)`} d="M-5 -33V49" stroke="#fff1aa" strokeWidth="4" strokeDasharray="3 4" />
          </g>
        </g>
      ))}
      <path className={s.flash} style={t(3, 5)} d="M-52 -26L0 -69L52 -26L0 33Z" fill="#fff3e7" />
      <ellipse className={s.ring} style={t(6.5, 4)} cy="39" rx="45" ry="12" stroke="#ffecbe" fill="none" strokeWidth="3" />
      <g className={s.arrive} style={t(3.2, 4.5, {"--ty":"-79px","--e":"cubic-bezier(.6,0,.7,1.25)"})}>
        <Piece owner={owner} unit="gf" size={76} />
      </g>
    </g>
  );
}

function Maximum({ owner }: GlyphProps) {
  return (
    <g className={art.art}>
      {seq(4, (i) => (
        <g key={i} transform={`rotate(${45 + i * 90})`}>
          <g className={s.arrive} style={t(.4 + i * .28, 4.2, {"--ty":"-43px", "--e":"cubic-bezier(.68,-.1,.93,.49)"})}>
            <path d="M-26 -45L-20 -82L0 -95L20 -82L26 -45L0 -22Z" fill="#0b3027" stroke="#8affcc" strokeWidth="2" />
            <path d="M-15 -69L0 -82L15 -69L0 -33Z" fill="#4fc49c" />
            <path d="M-6 -68L0 -75L6 -68L0 -50Z" fill="#fff3aa" />
          </g>
        </g>
      ))}
      <circle r="56" className={cx(s.ring,s.strokeHot)} style={t(5, 4)} />
      <circle r="40" className={s.stamp} style={t(4, 2)} fill="#09272c" stroke="#beffdd" strokeWidth="3" />
      <g className={s.pop} style={t(5, 2)}>
        <Piece owner={owner} unit="mf" size={74} />
      </g>
      <g className={cx(art.legend,s.rise)} style={t(5.5, 2)}>
        <rect x="-77" y="44" width="154" height="25" fill="#031e21" stroke="#81ffc8" />
        <text y="61" letterSpacing="1">Eidolon Maximum</text>
      </g>
    </g>
  );
}

function Touchdown({ owner }: GlyphProps) {
  return (
    <g className={art.art}>
      <path d="M-87 29H87L60 47H-60Z" className={s.fadeIn} style={t(0, 2)} fill="#143047" stroke="#86edff" />
      <g className={art.land}>
        {[-1, 1].map((side) => (
          <g key={side} transform={`scale(${side} 1)`}>
            <path className={cx(s.wither,art.before)} style={t(4.7, 2, {"--sx":".3","--sy":"1"})}
              d="M23 -19L47 -38L95 20L47 10L45 37L24 25Z" fill="#164a5a" stroke="#75f8ff" strokeWidth="3" />
          </g>
        ))}
        <Piece owner={owner} unit="mf" size={95} />
      </g>
      {seq(2, (i) => <ellipse key={i} cy="29" rx="53" ry="11" fill="none" stroke="#b6ffff" strokeWidth="3"
        className={s.ring} style={t(6 + i, 4)} />)}
    </g>
  );
}

/** Maximum repairs itself before combat: armour clamps lock, the breach cools. */
function Refit({ owner }: GlyphProps) {
  return (
    <g className={art.art}>
      <Piece owner={owner} unit="mf" size={104} />
      <path d="M-14 -43L12 -8L-5 5L18 37" stroke="#ff6949" strokeWidth="7" fill="none"
        className={cx(s.depart, art.before)} style={t(4, 1)} />
      {[-1, 1].map((side) => (
        <g key={side} transform={`scale(${side} 1)`}>
          <path className={s.arrive} style={t(0, 4.5, { "--tx": "66px", "--e": "cubic-bezier(.68,-.14,.86,.75)" })}
            d="M40 -46L66 -29V29L40 46L30 32L47 20V-20L30 -32Z" fill="#164339" stroke="#8affce" strokeWidth="4" />
        </g>
      ))}
      <circle r="56" className={cx(s.ring, s.strokeHot)} style={t(4.5, 5)} />
      <path className={s.stamp} style={t(4, 2.5)} fill="#a2ffd3" stroke="#133b26" strokeWidth="2"
        d="M-9 -24H9V-9H24V9H9V24H-9V9H-24V-9H-9Z" />
    </g>
  );
}

const GLYPHS = {
  refit: Refit,
  maximum: Maximum,
  recall: Recall,
  vigilia: Vigilia,
  lazax: Lazax,
  touchdown: Touchdown,
  gravleash: Gravleash,
  devotion: Devotion,
  avernus: Avernus,
  terraces: Terraces,
  starlancer: Starlancer,
  starforge: StarForge,
  orbitaldrop: OrbitalDrop,
  assimilate: Assimilate,
  sleeper: Sleeper,
  edict: Edict,
  indoctrinate: Indoctrinate,
  foresight: Foresight,
  mitosis: Mitosis,
  reclamation: Reclamation,
  deorbit: Deorbit,
  biomes: Biomes,
  peace: PeaceSeal,
  toll: Toll,
  plot: Plot,
  watcher: Watcher,
  liberate: Liberate,
  mageon: Mageon,
  vortex: Vortex,
  ambush: Ambush,
  munitions: Munitions,
  exotrireme: Exotrireme,
  hylarim: Hylarim,
  singularity: Singularity,
  devourmaw: DevourMaw,
  rewind: Rewind,
  raid: Raid,
  splicer: Splicer,
  eidolon: Eidolon,
  seraphs: Seraphs,
  salvage: Salvage,
} satisfies Record<string, (props: GlyphProps) => ReactElement>;

export type SignatureGlyphName = keyof typeof GLYPHS;

/** Every glyph name (guards and tests iterate over these). */
export const SIGNATURE_GLYPHS = Object.keys(GLYPHS) as SignatureGlyphName[];

/** How much larger than its 200 x 200 box a glyph is drawn on the map (readable at 40 % zoom). */
export const MAP_GLYPH_SCALE = 1.9;

/**
 * Battle glyphs drawn in a small box are enlarged to the size of the ones with real units.
 * Indoctrination is smaller: one soldier changes sides. Eidolon too: one mech takes off, and it is
 * no larger than the ships beside it.
 */
const BATTLE_GLYPH_SCALE: Partial<Record<SignatureGlyphName, number>> = {
  indoctrinate: 0.75,
  eidolon: 1.05,
  edict: 1.4,
  exotrireme: 1.4,
  singularity: 1.6,
  devourmaw: 1.5,
  rewind: 1.3,
  splicer: 1.3,
  seraphs: 1.4,
  salvage: 1.4,
  // Two coins, two shells and the breech: the shells as long as a cruiser beside them.
  munitions: 1.3,
  // One mech, one card and a wing: drawn as large as the ships it stands among.
  watcher: 1.5,
};

/**
 * One signature glyph around (0, 0). The host sets `--tone` and `--fx-ms` (and on the map `--d`,
 * the stagger between systems); `mirror` flips a battle glyph so it faces -x. `surface="map"` is the
 * large version with heavy strokes; `owner` gives its units their colour and `scale` makes it smaller
 * where several marks share one system.
 */
export function SignatureGlyph({
  name,
  planet,
  mirror = false,
  surface = "battle",
  owner,
  rival,
  scale = MAP_GLYPH_SCALE,
}: {
  name: SignatureGlyphName;
  planet?: string;
  mirror?: boolean;
  surface?: "map" | "battle";
  owner?: SignatureOwner;
  rival?: SignatureOwner;
  scale?: number;
}) {
  const Draw: (props: GlyphProps) => ReactElement = GLYPHS[name];
  const size = BATTLE_GLYPH_SCALE[name] ?? 1;
  const battle = mirror ? `scale(${-size} ${size})` : size === 1 ? undefined : `scale(${size})`;
  const transform = surface === "map" ? `scale(${scale})` : battle;
  return (
    <g className={s.sig} data-sig={name} data-surface={surface} transform={transform}>
      <Draw owner={owner} rival={rival} surface={surface} planet={planet} />
    </g>
  );
}
