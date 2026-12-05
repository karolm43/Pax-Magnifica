/**
 * The PAX 1.0 mark (T-0081): a map hexagon framed by a laurel wreath, one colour
 * (`currentColor`), drawn by us — no third-party logo. Legible from 12 px up.
 *
 * Motif (user decision 2026-12-05): the hexagon is the system tile every TI4 map is
 * made of; the laurel is the "Pax" of the name, the peace wreath of a ruling pact.
 *
 * Three takes exist on `/dev/ui` ("PAX DLC" section); `star` ships (user pick 2026-12-05): the open
 * wreath crowned by a four-point star, which flashes when the DLC tile is switched on.
 * The SVG parts carry `data-part` (`hex`, `stem`, `leaf`, `star`) so a surface such as
 * `PaxDlcTile` can animate them; stems have `pathLength="1"` for a draw-on stroke.
 */
import type { CSSProperties } from "react";

export type PaxIconVariant = "wreath" | "open" | "star";

export type PaxIconProps = {
  /** Rendered size in px (square). */
  size?: number;
  variant?: PaxIconVariant;
  /** Accessible name; without it the icon is decorative (`aria-hidden`). */
  title?: string;
  className?: string;
  style?: CSSProperties;
};

type Pt = { x: number; y: number };

/** One wreath branch (the left one; the right is its mirror) as a cubic bezier. */
type Branch = { p0: Pt; p1: Pt; p2: Pt; p3: Pt; leaves: number[] };

type Geometry = {
  hex: { cx: number; cy: number; r: number };
  branch: Branch;
  star: boolean;
};

const GEOMETRY: Record<PaxIconVariant, Geometry> = {
  // Full wreath: the branches rise from the base and almost meet over the tile.
  wreath: {
    hex: { cx: 12, cy: 11.6, r: 4.9 },
    branch: {
      p0: { x: 10.6, y: 21.4 },
      p1: { x: 3.4, y: 19.6 },
      p2: { x: 1.2, y: 10.4 },
      p3: { x: 7.6, y: 3.2 },
      leaves: [0.2, 0.42, 0.64, 0.86],
    },
    star: false,
  },
  // Open wreath: shorter branches, a larger tile — the boldest at 12 px.
  open: {
    hex: { cx: 12, cy: 10.4, r: 5.8 },
    branch: {
      p0: { x: 10.4, y: 21.6 },
      p1: { x: 4, y: 20.4 },
      p2: { x: 1.4, y: 15 },
      p3: { x: 2.6, y: 7.4 },
      leaves: [0.24, 0.52, 0.8],
    },
    star: false,
  },
  // Open wreath crowned by a small four-point star in the gap.
  star: {
    hex: { cx: 12, cy: 12.6, r: 4.6 },
    branch: {
      p0: { x: 10.6, y: 21.6 },
      p1: { x: 3.6, y: 20 },
      p2: { x: 1.4, y: 12.4 },
      p3: { x: 5, y: 5.6 },
      leaves: [0.22, 0.48, 0.74],
    },
    star: true,
  },
};

function bezier(b: Branch, t: number): Pt {
  const u = 1 - t;
  const a = u * u * u;
  const c1 = 3 * u * u * t;
  const c2 = 3 * u * t * t;
  const d = t * t * t;
  return {
    x: a * b.p0.x + c1 * b.p1.x + c2 * b.p2.x + d * b.p3.x,
    y: a * b.p0.y + c1 * b.p1.y + c2 * b.p2.y + d * b.p3.y,
  };
}

function tangent(b: Branch, t: number): Pt {
  const u = 1 - t;
  const x =
    3 * u * u * (b.p1.x - b.p0.x) + 6 * u * t * (b.p2.x - b.p1.x) + 3 * t * t * (b.p3.x - b.p2.x);
  const y =
    3 * u * u * (b.p1.y - b.p0.y) + 6 * u * t * (b.p2.y - b.p1.y) + 3 * t * t * (b.p3.y - b.p2.y);
  const len = Math.hypot(x, y) || 1;
  return { x: x / len, y: y / len };
}

const round = (n: number) => Math.round(n * 100) / 100;

function hexPoints({ cx, cy, r }: Geometry["hex"]): string {
  // Flat-top hexagon, the orientation of the map tiles.
  return Array.from({ length: 6 }, (_, i) => {
    const angle = (Math.PI / 3) * i;
    return `${round(cx + r * Math.cos(angle))},${round(cy + r * Math.sin(angle))}`;
  }).join(" ");
}

type Leaf = { cx: number; cy: number; angle: number };

const LEAF_RX = 2;
const LEAF_RY = 0.85;

function leafAt(b: Branch, t: number, side: 1 | -1, lean: number): Leaf {
  const p = bezier(b, t);
  const d = tangent(b, t);
  // The branch runs clockwise from the base, so the outward normal is (d.y, -d.x).
  const n = { x: d.y * side, y: -d.x * side };
  const dir = { x: d.x * lean + n.x, y: d.y * lean + n.y };
  const len = Math.hypot(dir.x, dir.y);
  const ux = dir.x / len;
  const uy = dir.y / len;
  // The leaf's base sits on the stem; it points up the branch, toward the tip.
  return {
    cx: round(p.x + ux * LEAF_RX * 0.85),
    cy: round(p.y + uy * LEAF_RX * 0.85),
    angle: round((Math.atan2(uy, ux) * 180) / Math.PI),
  };
}

/** Leaves of the left branch: an outer leaf at each step, an inner one between, a tip leaf. */
function leaves(b: Branch): Leaf[] {
  const out: Leaf[] = [];
  b.leaves.forEach((t, i) => {
    out.push(leafAt(b, t, 1, 1.25));
    const next = b.leaves[i + 1];
    if (next !== undefined) out.push(leafAt(b, (t + next) / 2, -1, 1.6));
  });
  out.push(leafAt(b, 1, 1, 6));
  return out;
}

function stemPath(b: Branch): string {
  const f = (p: Pt) => `${round(p.x)} ${round(p.y)}`;
  return `M${f(b.p0)} C${f(b.p1)} ${f(b.p2)} ${f(b.p3)}`;
}

type Shape = { hex: string; stem: string; leaves: Leaf[]; star: boolean };

const SHAPES: Record<PaxIconVariant, Shape> = Object.fromEntries(
  (Object.keys(GEOMETRY) as PaxIconVariant[]).map((key) => {
    const g = GEOMETRY[key];
    return [key, { hex: hexPoints(g.hex), stem: stemPath(g.branch), leaves: leaves(g.branch), star: g.star }];
  }),
) as Record<PaxIconVariant, Shape>;

/** The branch is drawn once and mirrored around the vertical axis (x = 12). */
function BranchShape({ shape, side }: { shape: Shape; side: "left" | "right" }) {
  return (
    <g transform={side === "right" ? "translate(24 0) scale(-1 1)" : undefined}>
      <path
        data-part="stem"
        d={shape.stem}
        pathLength={1}
        fill="none"
        stroke="currentColor"
        strokeWidth={1.5}
        strokeLinecap="round"
      />
      {shape.leaves.map((leaf, i) => (
        <g key={i} transform={`translate(${leaf.cx} ${leaf.cy}) rotate(${leaf.angle})`}>
          <ellipse
            data-part="leaf"
            rx={LEAF_RX}
            ry={LEAF_RY}
            fill="currentColor"
            style={{ "--pax-leaf-i": i } as CSSProperties}
          />
        </g>
      ))}
    </g>
  );
}

export function PaxIcon({ size = 16, variant = "star", title, className, style }: PaxIconProps) {
  const shape = SHAPES[variant];
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      className={className}
      style={style}
      data-variant={variant}
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
      focusable="false"
    >
      <BranchShape shape={shape} side="left" />
      <BranchShape shape={shape} side="right" />
      <polygon data-part="hex" points={shape.hex} fill="currentColor" strokeLinejoin="round" />
      {shape.star && (
        <path
          data-part="star"
          d="M12 1.6 L12.9 3.7 L15 4.6 L12.9 5.5 L12 7.6 L11.1 5.5 L9 4.6 L11.1 3.7 Z"
          fill="currentColor"
        />
      )}
    </svg>
  );
}
