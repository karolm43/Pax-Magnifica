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
import type { CSSProperties, ReactElement } from "react";

import { getColorAlias } from "@/entities/lookup/colors";
import { Unit } from "@/shared/ui/Unit";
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
type GlyphProps = { owner?: SignatureOwner; rival?: SignatureOwner; surface?: "map" | "battle" };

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

/** Mahact Edict: a gene helix twists across, a rival's command token is dragged into the fleet. */
function Edict() {
  const helix = (phase: number) =>
    seq(13, (i) => {
      const x = -70 + (i / 12) * 140;
      const y = Math.sin((i / 12) * Math.PI * 3 + phase) * 16;
      return `${i ? "L" : "M"} ${x.toFixed(1)} ${y.toFixed(1)}`;
    }).join(" ");
  return (
    <>
      <Frame impact={3} />
      <path className={cx(s.stroke, s.draw)} d={helix(0)} pathLength={100} style={t(0, 3)} />
      <path className={cx(s.strokeHot, s.draw)} d={helix(Math.PI)} pathLength={100} style={t(0.4, 3)} />
      <circle className={cx(s.strokeDash, s.spin)} r={52} style={t(2, 6, { "--rot": "200deg" })} />
      <g transform="translate(60 0)">
        <path className={cx(s.body, s.depart)} d={hex(14)} style={t(3, 5, { "--tx": "-112px" })} />
      </g>
    </>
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

/** Xxcha Peace Accords: a shell seal settles over the planet, olive branches unfold around it. */
function PeaceSeal() {
  return (
    <>
      <Frame impact={2.5} />
      <path className={cx(s.strokeBold, s.draw)} d={hex(44)} pathLength={100} style={t(0.5, 2.5)} />
      <circle className={cx(s.body, s.stamp)} r={22} style={t(0.5, 2)} />
      {[-1, 1].map((dir) => (
        <path key={dir} className={cx(s.stroke, s.draw)} d={`M 0 36 Q ${dir * 52} 22 ${dir * 40} -26`} pathLength={100} style={t(2.5, 2.5)} />
      ))}
      {seq(6, (i) => (
        <ellipse
          key={i}
          className={cx(s.fillTone, s.pop)}
          cx={(i % 2 ? 1 : -1) * (34 + (i >> 1) * 4)}
          cy={20 - (i >> 1) * 18}
          rx={6}
          ry={3}
          style={t(3.5 + i * 0.12, 1.5)}
        />
      ))}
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

/** Empyrean Watcher: an eye opens over the mech, gazes, and the cancelled card shatters. */
function Watcher() {
  const shards = [
    "M -15 -21 L 2 -21 L -4 0 L -15 -4 Z",
    "M 2 -21 L 15 -21 L 15 2 L -4 0 Z",
    "M -15 -4 L -4 0 L -2 21 L -15 21 Z",
    "M -4 0 L 15 2 L 15 21 L -2 21 Z",
  ];
  return (
    <>
      <Frame impact={4} />
      <path className={cx(s.stroke, s.draw)} d="M -46 -46 Q 0 -78 46 -46 Q 0 -14 -46 -46 Z" pathLength={100} style={t(0, 2)} />
      <circle className={cx(s.fillHot, s.pop)} cy={-46} r={9} style={t(1.5, 1.5)} />
      {shards.map((d, i) => (
        <g key={i} transform="translate(0 18)">
          <path
            className={cx(s.fillSoft, s.depart)}
            d={d}
            style={t(4 + i * 0.1, 3, { "--tx": `${(i % 2 ? 1 : -1) * 34}px`, "--ty": `${i < 2 ? -26 : 30}px`, "--rot": `${(i % 2 ? 1 : -1) * 40}deg` })}
          />
        </g>
      ))}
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

/** Yssaril Mageon Implants: a shadow claw dips into the rival's home and lifts a face-down card. */
function Mageon() {
  return (
    <>
      <Frame impact={3} />
      <ellipse className={cx(s.shade, s.fadeIn)} rx={56} ry={40} style={t(0, 2)} />
      {seq(3, (i) => (
        <path
          key={i}
          className={cx(s.stroke, s.drawOut)}
          d={`M ${-22 + i * 22} -88 Q ${-14 + i * 22} -30 ${-26 + i * 22} -6`}
          pathLength={100}
          style={t(1 + i * 0.2, 3)}
        />
      ))}
      <g className={s.depart} style={t(4, 4, { "--ty": "-70px", "--rot": "-12deg" })}>
        <g className={s.body}>
          <Card y={10} />
        </g>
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

/** Letnev Munitions Reserves: spent casings eject, the chosen dice are reloaded and re-thrown. */
function Munitions() {
  return (
    <>
      <Frame impact={4} />
      <circle className={cx(s.stroke, s.draw)} r={40} pathLength={100} style={t(0, 2)} />
      {seq(3, (i) => (
        <rect
          key={i}
          className={cx(s.fillTone, s.depart)}
          x={-4}
          y={-12}
          width={8}
          height={22}
          rx={3}
          style={t(1 + i * 0.25, 3, { "--tx": `${-40 - i * 18}px`, "--ty": `${-60 - i * 14}px`, "--rot": `${-150 - i * 40}deg` })}
        />
      ))}
      {[52, 96].map((x, i) => (
        <g key={x} className={s.fall} style={t(4 + i * 0.3, 2, { "--ty": "-60px" })}>
          <g className={s.body}>
            <Die x={x} y={0} />
          </g>
          <circle className={s.fillHot} cx={x} r={4} />
        </g>
      ))}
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

/** Jol-Nar J.N.S. Hylarim: a natural 9/10 flares blue and splits into three lances. */
function Hylarim() {
  return (
    <>
      <Frame impact={3} />
      <g className={cx(s.body, s.pop)} style={t(0, 1.5)}>
        <Die x={-50} y={0} size={44} />
      </g>
      <circle className={cx(s.fillHot, s.flash)} cx={-50} r={30} style={t(2, 2)} />
      {[-60, 0, 60].map((y, i) => (
        <path key={y} className={cx(s.strokeHot, s.drawOut)} d={`M -26 0 L 150 ${y}`} pathLength={100} style={t(3 + i * 0.2, 2.5)} />
      ))}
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

/**
 * Naaz-Rokha Eidolon: the mech stands, flips like its card and takes off as Z-Grav Eidolon - the
 * same plastic piece, now a ship: thrusters under its feet and rings of cancelled gravity below.
 */
function Eidolon({ owner }: GlyphProps) {
  const mech = (
    <g transform="scale(2.1)">
      <Piece unit="mf" owner={owner} size={46} />
    </g>
  );
  return (
    <>
      <ellipse className={cx(s.shade, s.fadeIn)} cy={10} rx={90} ry={100} style={t(0, 1.5)} />
      {seq(3, (i) => (
        <ellipse key={i} className={cx(s.stroke, s.ring)} cy={78 + i * 8} rx={50} ry={13} style={t(3.6 + i * 1.2, 5, { "--s1": 1.9 })} />
      ))}
      <g transform="translate(0 28)" data-part="ground">
        <g className={s.wither} style={t(2, 1.4, { "--sx": 0.05, "--sy": 1 })}>
          {mech}
        </g>
      </g>
      <g transform="translate(0 -22)" data-part="space">
        <g className={s.arrive} style={t(3.4, 4, { "--ty": "50px", "--e": "cubic-bezier(0.5, 0, 0.2, 1)" })}>
          {[-17, 17].map((x, i) => (
            <g key={x} className={s.flame} style={t(4 + i * 0.2, 1.6)}>
              <path className={s.fillTone} d={`M ${x - 12} 38 Q ${x - 10} 70 ${x} 100 Q ${x + 10} 70 ${x + 12} 38 Z`} />
              <path className={s.fillHot} d={`M ${x - 6} 38 Q ${x - 5} 58 ${x} 74 Q ${x + 5} 58 ${x + 6} 38 Z`} />
            </g>
          ))}
          <g className={s.flipIn} style={t(3.4, 1.4)}>
            {mech}
          </g>
        </g>
      </g>
    </>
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

const GLYPHS = {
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
  eidolon: 0.6,
  edict: 1.4,
  exotrireme: 1.4,
  singularity: 1.6,
  devourmaw: 1.5,
  rewind: 1.3,
  splicer: 1.3,
  seraphs: 1.4,
  salvage: 1.4,
};

/**
 * One signature glyph around (0, 0). The host sets `--tone` and `--fx-ms` (and on the map `--d`,
 * the stagger between systems); `mirror` flips a battle glyph so it faces -x. `surface="map"` is the
 * large version with heavy strokes; `owner` gives its units their colour and `scale` makes it smaller
 * where several marks share one system.
 */
export function SignatureGlyph({
  name,
  mirror = false,
  surface = "battle",
  owner,
  rival,
  scale = MAP_GLYPH_SCALE,
}: {
  name: SignatureGlyphName;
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
      <Draw owner={owner} rival={rival} surface={surface} />
    </g>
  );
}
