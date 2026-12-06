import { getPrimaryColorCSS } from "@/entities/lookup/colors";

/*
 * Super Dreadnought hull hardware (L1Z1X, rule U1 pilot T-0137).
 * Motif source: the Super Dreadnought II flavour text (`entities/lore/cardLore.ts` "sdn2": "Black iron
 * and red optical arrays ... mounting enough plasma batteries to level a capital city from high
 * orbit") and the card text (BOMBARDMENT, SUSTAIN DAMAGE, `assets/data/technologies/pok.json` sdn2).
 * So: black-iron armour, plasma battery turrets, red optical sensors; II adds the heavy kit.
 *
 * Drawn in the 77x77 frame of the shared `dn` sprite (`renderedSpriteDimensions.ts` dn). Parts use a
 * local hull frame: origin at the hull centre, +x towards the nose (the sprite points up-left),
 * +y towards the upper-right flank. Static: motion lives only in the battle shot effect.
 */

const IRON = "#25282f";
const IRON_HI = "#555b66";
const EDGE = "#07080a";
const RED = "#e3222c";
const RED_HOT = "#ff7a66";

/** Hull centre and heading of the `dn` sprite in its 77x77 frame (measured on the sheet). */
const HULL = "translate(36 40) rotate(-132)";

type TurretProps = {
  x: number;
  y: number;
  r: number;
  barrels: number[];
  len: number;
  trim: string;
};

/** Plasma battery: barrels forward (+x), black-iron base ring in the player colour, red sight. */
function Turret({ x, y, r, barrels, len, trim }: TurretProps) {
  return (
    <g>
      {barrels.map((off) => (
        <g key={off}>
          <rect
            x={x}
            y={y + off - 1.2}
            width={len}
            height={2.4}
            rx={0.6}
            fill={IRON_HI}
            stroke={EDGE}
            strokeWidth={0.8}
          />
          <rect x={x + len - 2} y={y + off - 1.2} width={2} height={2.4} fill={RED} />
        </g>
      ))}
      <circle cx={x} cy={y} r={r} fill={IRON} stroke={EDGE} strokeWidth={1} />
      <circle cx={x} cy={y} r={r - 1.6} fill="none" stroke={trim} strokeWidth={1.5} />
      <circle cx={x - r * 0.25} cy={y} r={r * 0.32} fill={RED} />
    </g>
  );
}

type PlateProps = { points: string; trim: string; trimLine?: string; fill?: string };

/** Armour plate clamped on the hull: black iron, dark edge, a trim stripe in the player colour. */
function Plate({ points, trim, trimLine, fill = IRON }: PlateProps) {
  return (
    <g>
      <polygon
        points={points}
        fill={fill}
        stroke={EDGE}
        strokeWidth={1}
        strokeLinejoin="round"
      />
      {trimLine && (
        <polyline points={trimLine} fill="none" stroke={trim} strokeWidth={2} strokeLinecap="round" />
      )}
    </g>
  );
}

/** Red optical sensor (the Mindnet's "red optical arrays"). */
function Eye({ x, y, r }: { x: number; y: number; r: number }) {
  return (
    <g>
      <circle cx={x} cy={y} r={r + 0.9} fill={EDGE} />
      <circle cx={x} cy={y} r={r} fill={RED} />
      <circle cx={x + r * 0.3} cy={y - r * 0.3} r={r * 0.35} fill={RED_HOT} />
    </g>
  );
}

/**
 * Version I: the red hull keeps most of its colour - one black-iron armour collar across the
 * middle (player-colour stripe), one big twin plasma battery forward, a red optical eye aft.
 */
function LevelOne({ trim }: { trim: string }) {
  return (
    <g data-part="sdn-1">
      <Plate points="-11,-13.5 5,-12 5,12 -11,13.5" trim={trim} trimLine="-3,-12.2 -3,12.2" />
      <Turret x={18} y={0} r={7} barrels={[-2.2, 2.2]} len={14} trim={trim} />
      <Eye x={-22} y={1} r={3.8} />
    </g>
  );
}

/**
 * Version II: reads black instead of red - a black-iron armoured spine down the whole hull, a
 * spinal plasma lance past the nose, a heavier collar, two big batteries (twin forward, triple
 * aft) and two armoured fins off the stern. The silhouette changes: lance and fins stick out.
 */
function LevelTwo({ trim }: { trim: string }) {
  return (
    <g data-part="sdn-2">
      {/* Stern fins (sensor vanes with red tips). */}
      <polygon points="-20,12 -42,26 -31,9" fill={IRON} stroke={EDGE} strokeWidth={1} strokeLinejoin="round" />
      <polygon points="-20,-10 -43,-24 -31,-8" fill={IRON} stroke={EDGE} strokeWidth={1} strokeLinejoin="round" />
      <circle cx={-42} cy={26} r={2.6} fill={RED} stroke={EDGE} strokeWidth={0.7} />
      <circle cx={-43} cy={-24} r={2.6} fill={RED} stroke={EDGE} strokeWidth={0.7} />
      {/* Spinal plasma lance past the nose. */}
      <rect x={26} y={-2} width={28} height={4} rx={1} fill={IRON_HI} stroke={EDGE} strokeWidth={0.9} />
      <circle cx={54} cy={0} r={3} fill={RED} stroke={EDGE} strokeWidth={0.8} />
      <circle cx={54.8} cy={-0.8} r={1.1} fill={RED_HOT} />
      {/* Armoured spine. */}
      <Plate
        points="37,0 22,-5.5 0,-9 -14,-10.5 -33,-10 -33,10 -14,10.5 0,9 22,5.5"
        trim={trim}
        trimLine="28,0 -30,0"
      />
      {/* Heavier collar, a lighter plate over the spine. */}
      <Plate points="-11,-15 7,-13.5 7,13.5 -11,15" trim={trim} fill={IRON_HI} trimLine="-2,-13.6 -2,13.6" />
      {/* Batteries. */}
      <Turret x={16} y={0} r={7} barrels={[-2.2, 2.2]} len={15} trim={trim} />
      <Turret x={-21} y={0} r={8} barrels={[-3, 0, 3]} len={13} trim={trim} />
      {/* Red optical slits on the collar ends. */}
      <Eye x={-1.5} y={-10.5} r={2} />
      <Eye x={-1.5} y={10.5} r={2} />
    </g>
  );
}

export function SuperDreadnoughtHardware({
  level,
  colorAlias,
}: {
  level: 1 | 2;
  colorAlias: string;
}) {
  const trim = getPrimaryColorCSS(colorAlias);
  return (
    <svg
      className="unit-hardware"
      data-hardware={`super-dreadnought-${level}`}
      viewBox="0 0 77 77"
      preserveAspectRatio="none"
      aria-hidden="true"
      focusable="false"
    >
      <g transform={HULL}>{level === 2 ? <LevelTwo trim={trim} /> : <LevelOne trim={trim} />}</g>
    </svg>
  );
}
