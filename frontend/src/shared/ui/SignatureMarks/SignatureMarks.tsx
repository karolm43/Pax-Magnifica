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
 */
import type { CSSProperties, ReactElement } from "react";

import s from "./SignatureMarks.module.css";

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

function Card({ x = 0, y = 0 }: { x?: number; y?: number }) {
  return <rect x={x - 15} y={y - 21} width={30} height={42} rx={4} />;
}

function Die({ x, y, size = 30 }: { x: number; y: number; size?: number }) {
  return <rect x={x - size / 2} y={y - size / 2} width={size} height={size} rx={size * 0.2} />;
}

// =============================================================================== map glyphs

/** Muaat Star Forge: the war sun's core swells white-hot, forged ships fly out on ember trails. */
function StarForge() {
  return (
    <>
      <Frame impact={3} />
      <circle className={cx(s.fillHot, s.pop)} r={16} style={t(0, 3)} />
      <circle className={cx(s.strokeBold, s.ring)} r={30} style={t(1, 4, { "--s1": 2.2 })} />
      {seq(3, (i) => (
        <g key={i} transform={`rotate(${i * 120 + 30})`}>
          <path className={cx(s.strokeHot, s.drawOut)} d="M 0 -26 L 0 -84" pathLength={100} style={t(3 + i * 0.3, 4)} />
          <g transform="translate(0 -92)">
            <path className={cx(s.fillTone, s.depart)} d={CHEVRON} style={t(4 + i * 0.3, 4, { "--ty": "-26px" })} />
          </g>
        </g>
      ))}
    </>
  );
}

/** Sol Orbital Drop: two heavy capsules burn in, punch into the planet, troops stand up. */
function OrbitalDrop() {
  return (
    <>
      <Frame impact={3.5} />
      {[-28, 26].map((x, i) => (
        <g key={x} transform={`translate(${x} 0)`}>
          <g className={s.fall} style={t(1 + i * 0.6, 2.5, { "--ty": "-150px" })}>
            <line className={s.strokeHot} x1={0} y1={-46} x2={0} y2={-14} />
            <path className={s.body} d="M 0 -18 L 11 -2 L 0 12 L -11 -2 Z" />
          </g>
          <ellipse className={cx(s.stroke, s.ring)} rx={38} ry={12} style={t(3.5 + i * 0.6, 3)} />
        </g>
      ))}
      {[-20, 20].map((x, i) => (
        <g key={x} transform={`translate(${x} 34)`}>
          <path className={cx(s.fillTone, s.rise)} d={CHEVRON} style={t(5 + i * 0.4, 2)} />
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

/** Titans Awaken: the sleeper rune turns and cracks, an armoured tower rises out of the planet. */
function Sleeper() {
  return (
    <>
      <Frame impact={3.5} />
      <circle className={cx(s.strokeDash, s.spin)} r={46} style={t(0, 6, { "--rot": "120deg" })} />
      {seq(4, (i) => (
        <g key={i} transform={`rotate(${i * 90 + 20})`}>
          <path className={cx(s.strokeHot, s.draw)} d="M 0 -8 L 6 -22 L -2 -34 L 4 -46" pathLength={100} style={t(2 + i * 0.2, 2)} />
        </g>
      ))}
      <path className={cx(s.body, s.rise)} d="M -14 30 L -10 -26 L 0 -38 L 10 -26 L 14 30 Z" style={t(3.5, 3, { "--ty": "40px" })} />
      <circle className={cx(s.fillHot, s.pop)} cy={-18} r={5} style={t(6, 2)} />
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

/** Yin Indoctrination: a white halo opens over the rival infantry, its colour bleeds to Yin. */
function Indoctrinate() {
  return (
    <>
      <Frame impact={2} />
      {seq(2, (i) => (
        <circle key={i} className={cx(s.strokeHot, s.ring)} r={40} style={t(1 + i, 4, { "--s1": 1.4 })} />
      ))}
      {seq(8, (i) => (
        <g key={i} transform={`rotate(${i * 45})`}>
          <line className={cx(s.strokeHot, s.depart)} x1={0} y1={-46} x2={0} y2={-58} style={t(2 + i * 0.08, 3, { "--ty": "-12px" })} />
        </g>
      ))}
      <path className={cx(s.body, s.fadeOut)} d={CHEVRON} style={t(4, 2)} />
      <path className={cx(s.fillHot, s.fadeIn)} d={CHEVRON} style={t(4, 2)} />
    </>
  );
}

/** Naalu Foresight: violet after-images blink out, a strategy token clicks into place. */
function Foresight() {
  return (
    <>
      <Frame impact={5} />
      {seq(3, (i) => (
        <g key={i} transform={`translate(${-30 + i * 22} ${14 - i * 10})`}>
          <path className={cx(s.fillSoft, s.depart)} d={SHIP} style={t(0.5 + i * 0.4, 3, { "--tx": "40px", "--ty": "-20px" })} />
        </g>
      ))}
      {seq(2, (i) => (
        <circle key={i} className={cx(s.stroke, s.ring)} r={36} style={t(2 + i * 0.8, 3)} />
      ))}
      <g className={s.fall} style={t(4.5, 1.5, { "--ty": "-50px" })}>
        <path className={s.body} d={hex(18)} />
        <path className={s.strokeHot} d="M -7 0 L 0 -9 L 7 0 L 0 9 Z" />
      </g>
    </>
  );
}

/** Arborec Mitosis: a spore puff, a vine curls up, an infantry sprouts. */
function Mitosis() {
  return (
    <>
      <Frame impact={4.5} />
      {seq(8, (i) => (
        <g key={i} transform={`rotate(${i * 45})`}>
          <circle className={cx(s.fillTone, s.depart)} cy={-12} r={3.5} style={t(i * 0.1, 4, { "--ty": "-36px" })} />
        </g>
      ))}
      <path className={cx(s.strokeBold, s.draw)} d="M 0 40 C -16 18 -8 -2 4 -16 C 14 -28 12 -38 4 -46" pathLength={100} style={t(2, 3)} />
      <g transform="translate(4 -58)">
        <path className={cx(s.fillTone, s.pop)} d={CHEVRON} style={t(4.5, 2)} />
      </g>
    </>
  );
}

/** Winnu Reclamation: the imperial sigil stamps Mecatol, PDS and dock rise under a crown. */
function Reclamation() {
  return (
    <>
      <Frame impact={2.5} />
      <path className={cx(s.fillSoft, s.stamp)} d={hex(36)} style={t(0.5, 2)} />
      <path className={cx(s.fillTone, s.rise)} d="M -24 -40 L -13 -26 L 0 -46 L 13 -26 L 24 -40 L 18 -16 L -18 -16 Z" style={t(3, 2)} />
      <g transform="translate(34 30)">
        <path className={cx(s.body, s.rise)} d={PDS} style={t(4, 2.5)} />
      </g>
      <g transform="translate(-34 30)">
        <path className={cx(s.body, s.rise)} d={DOCK} style={t(4.5, 2.5)} />
      </g>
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
          <path
            className={cx(s.body, s.fall)}
            d="M -9 -7 L 5 -13 L 15 -3 L 7 11 L -6 9 L -13 0 Z"
            style={t(1 + i * 0.5, 2.5, { "--tx": `${(i - 1.5) * 34}px`, "--ty": "-160px" })}
          />
        </g>
      ))}
      <circle className={cx(s.fillHot, s.flash)} r={24} style={t(3.5, 2)} />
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
      {seq(3, (i) => (
        <circle key={i} className={cx(s.stroke, s.pop)} r={22 + i * 10} style={t(i * 0.3, 2)} />
      ))}
      <path className={cx(s.fillTone, s.pop)} d="M 0 -20 L 6 -4 L 18 10 L 0 6 L -18 10 L -6 -4 Z" style={t(1, 2)} />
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
      <ellipse className={cx(s.shade, s.fadeIn)} rx={60} ry={34} style={t(0, 2)} />
      <g className={s.arrive} style={t(0.5, 3, { "--ty": "40px" })}>
        <g className={s.body}>
          <Card />
        </g>
        <path className={s.strokeDash} d="M -9 -13 L 9 13 M 9 -13 L -9 13" />
      </g>
      <g className={s.fall} style={t(4, 1.5, { "--ty": "-70px" })}>
        <circle className={s.fillTone} cy={-22} r={9} />
      </g>
    </>
  );
}

/** Obsidian Neural Parasite: a violet needle drops onto rival infantry, which withers. */
function Parasite() {
  return (
    <>
      <Frame impact={2.5} />
      <path className={cx(s.strokeHot, s.drawOut)} d="M 0 -92 L 0 -18" pathLength={100} style={t(0.5, 2.5)} />
      <path className={cx(s.body, s.wither)} d={CHEVRON} style={t(3, 3, { "--sx": 0.6, "--sy": 0.1, "--origin": "center bottom" })} />
      {seq(6, (i) => (
        <g key={i} transform={`rotate(${i * 60 + 30})`}>
          <circle className={cx(s.fillTone, s.depart)} cy={-6} r={2.5} style={t(3 + i * 0.1, 3, { "--ty": "-30px" })} />
        </g>
      ))}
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

/** Last Bastion Liberate: a rally flag is planted, an infantry drops in beside it. */
function Liberate() {
  return (
    <>
      <Frame impact={4} />
      <path className={cx(s.strokeBold, s.draw)} d="M -8 40 L -8 -48" pathLength={100} style={t(0.5, 2)} />
      <path className={cx(s.fillTone, s.pop)} d="M -6 -48 L 34 -38 L -6 -26 Z" style={t(2, 2, { "--origin": "left center" })} />
      <g transform="translate(22 22)">
        <path className={cx(s.fillTone, s.fall)} d={CHEVRON} style={t(4, 2, { "--ty": "-80px" })} />
      </g>
    </>
  );
}

/** Deepwrought Visionaria Select: a research beam rises from the depths, a tech chip surfaces. */
function Visionaria() {
  return (
    <>
      <Frame impact={4} />
      <rect className={cx(s.halo, s.bloom)} x={-12} y={-90} width={24} height={130} style={t(0, 6)} />
      {seq(3, (i) => (
        <ellipse key={i} className={cx(s.stroke, s.ring)} cy={30} rx={34} ry={10} style={t(1 + i * 0.5, 3)} />
      ))}
      <g className={s.rise} style={t(4, 2, { "--ty": "40px" })}>
        <rect className={s.body} x={-20} y={-40} width={40} height={28} rx={5} />
        <line className={s.strokeHot} x1={-11} y1={-26} x2={11} y2={-26} />
      </g>
    </>
  );
}

/** Crimson Subatomic Splicer: fragments converge and a ship re-forms at the home dock. */
function Resplice() {
  const parts = ["M -16 -9 L 0 -4 L -9 0 Z", "M 0 -4 L 16 0 L 0 4 Z", "M -16 9 L 0 4 L -9 0 Z"];
  const from = [
    [-60, -50],
    [70, -30],
    [-40, 60],
  ];
  return (
    <>
      <Frame impact={4} />
      {parts.map((d, i) => (
        <path
          key={i}
          className={cx(s.fillTone, s.arrive)}
          d={d}
          style={t(1 + i * 0.3, 3, { "--tx": `${from[i][0]}px`, "--ty": `${from[i][1]}px` })}
        />
      ))}
      <path className={cx(s.strokeHot, s.fadeIn)} d={SHIP} style={t(4, 1)} />
    </>
  );
}

/** Ral Nel Nanomachines: a nano-grid knits itself together and a PDS assembles on the planet. */
function Nanoforge() {
  return (
    <>
      <Frame impact={3} />
      {seq(3, (i) => (
        <g key={i} transform={`translate(${(i - 1) * 26} ${i === 1 ? -14 : 8})`}>
          <path className={cx(s.strokeDash, s.draw)} d={hex(14)} pathLength={100} style={t(i * 0.3, 2)} />
        </g>
      ))}
      <path className={cx(s.body, s.rise)} d="M -14 28 L 0 -24 L 14 28 Z" style={t(3, 3, { "--ty": "30px" })} />
      {seq(5, (i) => (
        <g key={i} transform={`rotate(${i * 72})`}>
          <circle className={cx(s.fillHot, s.depart)} cy={-30} r={2} style={t(3 + i * 0.1, 2, { "--ty": "-14px" })} />
        </g>
      ))}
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

/** Mentak Ambush: raiders decloak from an asteroid shadow and fire first. */
function Ambush() {
  return (
    <>
      <Frame impact={4.5} r={70} />
      <rect className={cx(s.shade, s.fadeIn)} x={-150} y={-90} width={90} height={180} style={t(0, 2)} />
      {seq(3, (i) => (
        <g key={i} transform={`translate(-70 ${-50 + i * 50})`}>
          <path className={cx(s.fillTone, s.arrive)} d={SHIP} style={t(1 + i * 0.3, 2.5, { "--tx": "-70px" })} />
          <path className={cx(s.strokeHot, s.drawOut)} d="M 20 0 L 220 0" pathLength={100} style={t(4 + i * 0.25, 2)} />
          <circle className={cx(s.fillHot, s.flash)} cx={220} r={10} style={t(5 + i * 0.25, 2)} />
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

/** Sardakk Exotrireme II: the ram - claws rake the enemy line and the ships crumple. */
function Exotrireme() {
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
          <path className={cx(s.body, s.wither)} d={SHIP} style={t(4 + i * 0.3, 3, { "--sx": 0.5, "--sy": 0.8 })} />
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

/** Nekro Technological Singularity: the wreck dissolves into a data stream, a tech chip glitches in. */
function Singularity() {
  return (
    <>
      <Frame impact={5} />
      <g transform="translate(40 0)">
        <path className={cx(s.body, s.wither)} d={SHIP} style={t(0.5, 4, { "--sx": 0.2, "--sy": 0.2 })} />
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
      <rect className={cx(s.fillSoft, s.fadeIn)} x={-72} y={-62} width={44} height={30} rx={5} style={t(6.5, 2)} />
    </>
  );
}

/** Cabal Devour: a maw opens instead of the explosion and swallows the destroyed ship. */
function DevourMaw() {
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
        <path className={cx(s.fillTone, s.swallow)} d={SHIP} style={t(3, 4, { "--tx": "-90px" })} />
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

/** Argent Raid Formation: a V-formation strafing run, the spill-over cracks sustain armour. */
function Raid() {
  return (
    <>
      <Frame impact={4.5} />
      {seq(4, (i) => {
        const y = (i % 2 ? 1 : -1) * (12 + (i >> 1) * 30);
        return (
          <g key={i} transform={`translate(${-60 - (i >> 1) * 34} ${y})`}>
            <g className={s.arrive} style={t(0.5 + i * 0.2, 2.5, { "--tx": "-110px" })}>
              <path className={s.strokeDash} d="M -60 0 L -20 0" />
              <path className={s.fillTone} d={SHIP} />
            </g>
          </g>
        );
      })}
      {seq(2, (i) => (
        <g key={i} transform={`translate(90 ${-24 + i * 48})`}>
          <path className={cx(s.strokeHot, s.draw)} d="M -14 -16 L 2 -2 L -6 8 L 12 18" pathLength={100} style={t(4 + i * 0.3, 1.5)} />
        </g>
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

/** Naaz-Rokha Eidolon: the mech folds up and unfolds into its Z-Grav space form, thrusters ignite. */
function Eidolon() {
  return (
    <>
      <Frame impact={3} />
      <path className={cx(s.body, s.wither)} d="M -14 22 L -18 -6 L -8 -22 L 8 -22 L 18 -6 L 14 22 Z" style={t(0.5, 2, { "--sx": 0.15, "--sy": 1 })} />
      <path className={cx(s.fillTone, s.pop)} d={SHIP} style={t(3, 2)} />
      {[-5, 5].map((y, i) => (
        <path key={y} className={cx(s.strokeHot, s.drawOut)} d={`M -12 ${y} L -60 ${y}`} pathLength={100} style={t(4 + i * 0.2, 3)} />
      ))}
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
  parasite: Parasite,
  watcher: Watcher,
  liberate: Liberate,
  visionaria: Visionaria,
  resplice: Resplice,
  nanoforge: Nanoforge,
  mageon: Mageon,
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
} satisfies Record<string, () => ReactElement>;

export type SignatureGlyphName = keyof typeof GLYPHS;

/** Every glyph name (guards and tests iterate over these). */
export const SIGNATURE_GLYPHS = Object.keys(GLYPHS) as SignatureGlyphName[];

/**
 * One signature glyph around (0, 0). The host sets `--tone` and `--fx-ms` (and on the map `--d`,
 * the stagger between systems); `mirror` flips a battle glyph so it faces -x.
 */
export function SignatureGlyph({ name, mirror = false }: { name: SignatureGlyphName; mirror?: boolean }) {
  const Draw = GLYPHS[name];
  return (
    <g className={s.sig} data-sig={name} transform={mirror ? "scale(-1 1)" : undefined}>
      <Draw />
    </g>
  );
}
