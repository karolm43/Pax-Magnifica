/**
 * Znaczniki bohaterów w systemach (RULES.md 64.4) — każdy bohater ma własny rysunek pasujący
 * do frakcji (przepisy: `HERO_BOARD_FX`). Rysunki w układzie środka systemu; czas i kolor
 * z CSS (`--tone`, `--fx-ms`, `--d` = opóźnienie kolejnego systemu). Supernowa Muaat ma własny
 * komponent (`NovaMark` w `HeroBoardFxLayer`).
 */
import type { CSSProperties, ReactNode } from "react";
import type { Tile } from "@/entities/game/types";
import { HEX_PATH, TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import type { FxMark } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import base from "./HeroBoardFxLayer.module.css";
import fx from "./HeroFxMarks.module.css";

/** Stałe pseudolosowe (bez `Math.random` w renderze — ten sam wygląd u wszystkich graczy). */
const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));
const vars = (v: Record<string, string | number>) => v as CSSProperties;

export const center = (t: Tile) => ({
  x: t.properties.x + TILE_WIDTH / 2,
  y: t.properties.y + TILE_HEIGHT / 2,
});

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

/** Xxcha — Aegis: warstwy kopuły tarczy. */
function Aegis() {
  return (
    <>
      {seq(3, (i) => (
        <g key={i} style={vars({ "--i": i })}>
          <path className={base.dome} d="M -92 18 A 92 92 0 0 1 92 18 Z" />
          <ellipse className={base.domeBase} cx={0} cy={18} rx={92} ry={22} />
        </g>
      ))}
      <path className={fx.domeHex} d="M -60 -20 L -30 -38 L 0 -20 L 30 -38 L 60 -20 M -30 -38 L -30 -70 M 30 -38 L 30 -70" />
    </>
  );
}

/** Letnev — Void Transference: celowniki zaciskają się na flocie, potem „lock”. */
function Reticle() {
  return (
    <g className={fx.reticle}>
      <Ring n={4} offset={45}>
        {() => <path className={fx.bracket} d="M -28 -120 L -28 -134 L 28 -134 L 28 -120" />}
      </Ring>
      <circle className={fx.reticleRing} r={78} />
      <path className={fx.crosshair} d="M -150 0 L -40 0 M 40 0 L 150 0 M 0 -150 L 0 -40 M 0 40 L 0 150" />
      <circle className={fx.lockDot} r={10} />
    </g>
  );
}

/** Jol-Nar — Brilliance of the Hylar: obwody rozrastają się z rdzenia danych. */
function Circuit() {
  return (
    <>
      <Ring n={8} offset={22.5}>
        {(i) => (
          <>
            <path
              className={fx.trace}
              d={i % 2 ? "M 0 -34 L 0 -70 L 26 -96 L 26 -140" : "M 0 -34 L 0 -88 L -22 -110 L -22 -128"}
              pathLength={100}
            />
            <circle className={fx.node} cx={i % 2 ? 26 : -22} cy={i % 2 ? -140 : -128} r={7} />
          </>
        )}
      </Ring>
      <rect className={fx.chip} x={-30} y={-30} width={60} height={60} rx={6} />
      <rect className={fx.chipCore} x={-12} y={-12} width={24} height={24} />
    </>
  );
}

/** Mentak — Sleeper Cell: haki abordażowe na łańcuchach wbijają się i ściągają łup. */
function Grapple() {
  return (
    <>
      <Ring n={5} offset={18}>
        {() => (
          <g className={fx.hookArm}>
            <path className={fx.chain} d="M 0 -460 L 0 -64" pathLength={100} />
            <path className={fx.hook} d="M -16 -78 Q -16 -54 0 -54 Q 16 -54 16 -78 M 0 -54 L 0 -92" />
            <circle className={fx.spark} cy={-60} r={18} />
          </g>
        )}
      </Ring>
      <circle className={fx.plunder} r={44} />
    </>
  );
}

/** Argent Flight — Helix Protocol: podwójna spirala, po której pną się skrzydła. */
function Helix() {
  const strand = (phase: number) =>
    `M 0 260 ${seq(26, (k) => {
      const y = 260 - k * 21;
      return `L ${(Math.sin(k * 0.55 + phase) * 52).toFixed(1)} ${y}`;
    }).join(" ")}`;
  return (
    <g className={fx.helix}>
      <path className={fx.strand} d={strand(0)} pathLength={100} />
      <path className={fx.strand} data-b d={strand(Math.PI)} pathLength={100} />
      {seq(4, (i) => (
        <path key={i} className={fx.chevron} d="M -22 10 L 0 -8 L 22 10" style={vars({ "--i": i })} />
      ))}
    </g>
  );
}

/** Yin — Quantum Dissemination: kapsuły z klonami spadają i uderzają w planety. */
function Drop() {
  return (
    <>
      {PODS.map((p, i) => (
        <g key={i} transform={`translate(${p.x} ${p.y})`} style={vars({ "--i": i })}>
          <g className={fx.pod}>
            <line className={fx.podTrail} x1={0} y1={-90} x2={0} y2={-8} />
            <ellipse className={fx.podBody} rx={6} ry={11} />
          </g>
          <ellipse className={fx.podImpact} rx={30} ry={11} />
        </g>
      ))}
      <circle className={fx.yinRing} r={40} />
      <path className={fx.yinYang} d="M 0 -40 A 40 40 0 0 1 0 40 A 20 20 0 0 1 0 0 A 20 20 0 0 0 0 -40 Z" />
    </>
  );
}
const PODS = seq(7, (i) => ({ x: ((i * 53) % 150) - 75, y: ((i * 41) % 100) - 50 }));

/** L1Z1X — Dark Space Navigation: siatka heksów materializuje okręty, zakłócenia obrazu. */
function Warp() {
  return (
    <>
      {seq(4, (i) => (
        <path key={i} className={fx.warpHex} d={hex(150)} style={vars({ "--i": i })} />
      ))}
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
      <circle className={fx.harrowEye} r={16} />
    </>
  );
}

/** Saar — Armageddon Relay: fala uderzeniowa toczy się z doku na sąsiednie systemy. */
function Blast() {
  return (
    <>
      {seq(3, (i) => (
        <path key={i} className={fx.relay} d={hex(110 - i * 25)} style={vars({ "--i": i })} />
      ))}
      <circle className={fx.blastCore} r={70} />
      <circle className={fx.shock} r={120} />
      <circle className={fx.shock} data-late r={120} />
      <Ring n={14}>
        {(i) => <path className={fx.debris} d="M -4 0 L 0 -14 L 5 -2 Z" style={vars({ "--dist": `${-170 - ((i * 53) % 140)}px` })} />}
      </Ring>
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

/** Muaat — Star Forge: jądro war suna bieleje, rozżarzony pierścień ucieka na zewnątrz, a z kuźni
 * wylatują trzy iskry z szewronami (2 myśliwce / 1 niszczyciel odlane w gwieździe). */
function StarForge() {
  return (
    <>
      <circle className={fx.forgeCore} r={22} />
      {seq(2, (i) => (
        <circle key={i} className={fx.forgeRing} r={52} style={vars({ "--i": i })} />
      ))}
      {seq(3, (i) => (
        <g key={i} transform={`rotate(${i * 120 + 30})`} style={vars({ "--i": i })}>
          <path className={fx.forgeTrail} d="M 0 -34 L 0 -96" pathLength={100} />
          <path className={fx.forgeShip} d="M -7 -88 L 0 -100 L 7 -88 Z" />
        </g>
      ))}
    </>
  );
}

/** Sol — Orbital Drop: dwie ciężkie kapsuły z płomieniem lądują i biją w pył, a na planecie
 * stają dwa szewrony piechoty (inaczej niż rój małych kapsuł Yin). */
function OrbitalDrop() {
  return (
    <>
      {[-34, 28].map((x, i) => (
        <g key={x} transform={`translate(${x} 0)`} style={vars({ "--i": i })}>
          <g className={fx.orbPod}>
            <line className={fx.orbFlame} x1={0} y1={-150} x2={0} y2={-18} />
            <path className={fx.orbBody} d="M 0 -26 L 13 -4 L 0 14 L -13 -4 Z" />
          </g>
          <ellipse className={fx.orbDust} rx={42} ry={13} />
        </g>
      ))}
      {[-20, 20].map((x, i) => (
        <g key={x} className={fx.orbTroop} transform={`translate(${x} 8)`} style={vars({ "--i": i })}>
          <path d="M 0 -28 L 17 10 L 0 0 L -17 10 Z" />
        </g>
      ))}
    </>
  );
}

/** L1Z1X — Assimilate: czerwone ścieżki obwodu pełzną po planecie, obraz trzeszczy pasmami
 * zakłóceń, a na końcu skan obejmuje kafel w kolor Mindnetu. */
function Assimilate() {
  return (
    <>
      {CIRCUITS.map((d, i) => (
        <path
          key={i}
          className={fx.circuit}
          d={d}
          pathLength={100}
          transform={`rotate(${(i * 360) / CIRCUITS.length})`}
          style={vars({ "--i": i })}
        />
      ))}
      {seq(5, (i) => (
        <rect
          key={i}
          className={fx.splice}
          x={-140}
          y={-96 + i * 44}
          width={280}
          height={3 + (i % 3) * 3}
          style={vars({ "--i": i })}
        />
      ))}
      <circle className={fx.assimCore} r={13} />
      <circle className={fx.assimScan} r={94} />
    </>
  );
}
const CIRCUITS = seq(7, (i) => {
  const r = 34 + ((i * 13) % 26);
  return `M 0 0 L ${r} 0 L ${r + 22} ${i % 2 ? 16 : -16} L ${r + 52} ${i % 2 ? 16 : -16}`;
});

/** Titans — Awaken: uśpiona runa pęka, a z rozpadliny w planecie podnosi się opancerzona wieża
 * (PDS z żetonu sleepera) w różowym świetle magmy. */
function Sleeper() {
  return (
    <>
      <path className={fx.sleeperRune} d="M 0 -30 L 26 -15 L 26 15 L 0 30 L -26 15 L -26 -15 Z" />
      <path
        className={fx.sleeperRune}
        d="M 0 -12 L 10 -6 L 10 6 L 0 12 L -10 6 L -10 -6 Z"
        style={vars({ "--i": 1 })}
      />
      {SLEEPER_CRACKS.map(([x, y], i) => (
        <path
          key={i}
          className={fx.sleeperCrack}
          d={`M 0 0 L ${x} ${y}`}
          pathLength={100}
          style={vars({ "--i": i })}
        />
      ))}
      <g className={fx.sleeperTower}>
        <path className={fx.sleeperHull} d="M -16 26 L -22 -18 L 0 -40 L 22 -18 L 16 26 Z" />
        <path className={fx.sleeperGlow} d="M 0 -30 L 8 -12 L 0 6 L -8 -12 Z" />
      </g>
    </>
  );
}
const SLEEPER_CRACKS = [
  [26, 18],
  [-22, 24],
  [30, -16],
  [-28, -10],
  [18, -26],
];

/** Mahact — Edict: karmazynowa helisa genów sięga po żeton dowodzenia rywala i wciąga go do
 * floty Mahact; związana pieczęć pulsuje. */
function Edict() {
  return (
    <>
      {[0, Math.PI].map((phase, i) => (
        <path key={i} className={fx.edictHelix} d={helix(phase)} pathLength={100} />
      ))}
      <circle className={fx.edictRing} r={70} />
      <g className={fx.edictToken}>
        <path className={fx.edictChip} d="M 0 -9 L 8 -4 L 8 5 L 0 10 L -8 5 L -8 -4 Z" />
      </g>
    </>
  );
}
const helix = (phase: number) =>
  seq(13, (i) => {
    const t = i / 12;
    const x = -70 + t * 140;
    const y = Math.sin(t * Math.PI * 3 + phase) * 16 * (1 - t * 0.4);
    return `${i ? "L" : "M"} ${x.toFixed(1)} ${y.toFixed(1)}`;
  }).join(" ");

/** Yin — Indoctrination: nad piechotą rywala otwiera się białe halo i fale myśli; szewron
 * przesiąka kolorem Yin (z szarości wroga w biel bractwa). */
function Indoctrinate() {
  return (
    <>
      {seq(2, (i) => (
        <circle key={i} className={fx.haloRing} r={64} style={vars({ "--i": i })} />
      ))}
      {seq(10, (i) => (
        <path key={i} className={fx.mindRay} d="M 0 -74 L 0 -60" transform={`rotate(${i * 36})`} style={vars({ "--i": i })} />
      ))}
      <g className={fx.convertTroop}>
        <path className={fx.convertBody} d="M 0 -30 L 18 12 L 0 2 L -18 12 Z" />
      </g>
    </>
  );
}

/** Naalu — Foresight: the fleet blinks out of the rival's system as violet after-images and the
 * strategy token clicks down in the adjacent one. */
function Foresight() {
  return (
    <>
      {seq(3, (i) => (
        <path
          key={i}
          className={fx.fsGhost}
          d="M -34 0 L 0 -20 L 34 0 L 0 20 Z"
          transform={`translate(${i * 26} ${-i * 12})`}
          style={vars({ "--i": i })}
        />
      ))}
      {seq(2, (i) => (
        <circle key={i} className={fx.fsRipple} r={48} style={vars({ "--i": i })} />
      ))}
      <g className={fx.fsToken}>
        <path className={fx.fsTokenBody} d="M -18 -22 L 18 -22 L 24 0 L 18 22 L -18 22 L -24 0 Z" />
        <path className={fx.fsTokenMark} d="M -8 0 L 0 -11 L 8 0 L 0 11 Z" />
      </g>
    </>
  );
}

/** Arborec — Mitosis: a spore puff over the planet, a vine curls up and an infantry sprouts. */
function Mitosis() {
  return (
    <>
      {seq(8, (i) => (
        <circle
          key={i}
          className={fx.mitSpore}
          r={3.5}
          transform={`rotate(${i * 45}) translate(0 -30)`}
          style={vars({ "--i": i })}
        />
      ))}
      <path
        className={fx.mitVine}
        d="M 0 40 C -16 18 -8 -2 4 -16 C 14 -28 12 -38 4 -46"
        pathLength={100}
      />
      <path className={fx.mitSprout} d="M 4 -54 L 21 -37 L 4 -43 L -13 -37 Z" />
    </>
  );
}

/** Winnu — Reclamation: the golden imperial sigil stamps Mecatol Rex and a PDS and a space dock
 * rise out of the planet under a crown halo. */
function Reclamation() {  return (
    <>
      {seq(2, (i) => (
        <circle key={i} className={fx.recHalo} r={64} style={vars({ "--i": i })} />
      ))}
      <path className={fx.recSigil} d={hex(34)} />
      <path className={fx.recCrown} d="M -26 -46 L -14 -30 L 0 -52 L 14 -30 L 26 -46 L 20 -18 L -20 -18 Z" />
      <g className={fx.recPds}>
        <path d="M 34 18 L 47 42 L 21 42 Z" />
        <rect x="29" y="42" width="18" height="6" rx="2" />
      </g>
      <g className={fx.recDock}>
        <path d="M -54 42 L -54 20 L -43 20 L -43 33 L -23 33 L -23 20 L -12 20 L -12 42 Z" />
      </g>
    </>
  );
}

/** Saar — Deorbit Barrage: asteroid chunks break off the field, arc across and rain onto the
 * planet, leaving a dust ring and a crater. */
function Deorbit() {
  return (
    <>
      {seq(4, (i) => (
        <g key={i} className={fx.deoRock} style={vars({ "--i": i })}>
          <line className={fx.deoTrail} x1="0" y1="-34" x2="0" y2="-12" />
          <path d="M -10 -8 L 6 -15 L 17 -3 L 8 12 L -7 10 L -15 0 Z" />
        </g>
      ))}
      <circle className={fx.deoImpact} r={28} />
      {seq(2, (i) => (
        <circle key={i} className={fx.deoDust} r={50} style={vars({ "--i": i })} />
      ))}
    </>
  );
}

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
    </defs>
  );
}

// Own components in the layer: Nova Seed, Stellar Converter, Creuss (`CreussFxMarks`), Empyrean
// (`EmpyreanFxMarks`), Nomad (`NomadFxMarks`), Yssaril (`YssarilFxMarks`), Firmament (`FirmamentFxMarks`).
const DRAW: Record<
  Exclude<FxMark, "nova" | "maw" | "converter" | "rift" | "portal" | "voideye" | "tether" | "timewarp" | "keyhole" | "benediction" | "devour" | "overwing" | "covenant" | "archon" | "wavefunction" | "tide" | "dive" | "apollo" | "galvanize" | "icon" | "fragment" | "breach" | "mirrorswap" | "sundered" | "sever" | "signal" | "survival" | "miniaturize" | "dispatch" | "coil" | "orchestra" | "seethe" | "eternity">,
  () => ReactNode
> = {
  bloom: Bloom,
  beam: Beam,
  coins: Coins,
  slash: Slash,
  crown: Crown,
  forge: Forge,
  aegis: Aegis,
  reticle: Reticle,
  circuit: Circuit,
  grapple: Grapple,
  helix: Helix,
  drop: Drop,
  warp: Warp,
  blast: Blast,
  psi: Psi,
  awaken: Awaken,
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
};

/** Znacznik bohatera w jednym systemie: poświata heksu + rysunek frakcji. */
export function Mark({
  mark,
  tile,
  index,
  neighbors = [],
}: {
  mark: Exclude<FxMark, "nova" | "converter" | "rift" | "portal" | "voideye" | "tether" | "timewarp" | "keyhole" | "benediction" | "devour" | "overwing" | "covenant" | "archon" | "wavefunction" | "tide" | "dive" | "apollo" | "galvanize" | "icon" | "fragment" | "breach" | "mirrorswap" | "sundered" | "sever" | "signal" | "survival" | "miniaturize" | "dispatch" | "coil" | "orchestra" | "seethe" | "eternity">;
  tile: Tile;
  index: number;
  /** Sąsiednie kafle (Cabal: macki sięgają do nich). */
  neighbors?: Tile[];
}) {
  const c = center(tile);
  const Draw = mark === "maw" ? null : DRAW[mark];
  return (
    <g
      className={base.mark}
      data-mark={mark}
      // Kolejne systemy odpalają z lekkim przesunięciem — fala zamiast jednego błysku.
      style={vars({ "--d": `${Math.min(index, 12) * 90}ms` })}
    >
      <path className={base.hex} d={HEX_PATH} transform={`translate(${tile.properties.x} ${tile.properties.y})`} />
      <g transform={`translate(${c.x} ${c.y})`}>
        {Draw ? (
          <Draw />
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
