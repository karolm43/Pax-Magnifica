import { useId, type CSSProperties } from "react";
import {
  ENCORE_BOARD_FX, type FxMark, type HeroFxRun,
} from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import type { Tile } from "@/entities/game/types";
import { getPlanetData } from "@/entities/lookup/planets";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { Piece, type SignatureOwner } from "@/shared/ui/SignatureMarks/SignatureMarks";
import { center, markPoint, signatureUnits } from "./HeroFxMarks";
import s from "./FactionFx.module.css";

type Mark = keyof typeof ENCORE_BOARD_FX;
type Point = { x: number; y: number };
const at = ({ x, y }: Point) => `translate(${x} ${y})`;
const seq = <T,>(count: number, draw: (i: number) => T) => Array.from({ length: count }, (_, i) => draw(i));
const vars = (props: Record<string, number | string>) => props as CSSProperties;
const ink = (name: string) => `rgb(var(--${name}))`;
const shift = (x: number, y: number) => vars({ "--x": `${x}px`, "--y": `${y}px` });

export function isFactionMark(mark: FxMark): mark is Mark {
  return Object.hasOwn(ENCORE_BOARD_FX, mark);
}

// Reserve a place for each type before filling the row with repeated casualties.
function visibleLosses(counts: Record<string, number>) {
  const limit = 8;
  const types = Object.entries(counts).filter(([, count]) => count > 0).slice(0, limit);
  let spare = limit - types.length;
  return Object.fromEntries(types.map(([type, count]) => {
    const extra = Math.min(count - 1, spare);
    spare -= extra;
    return [type, 1 + extra];
  }));
}

/** A torn lip seen edge-on. The same cut opens a shipyard, eats intruders and
 * leaves an afterimage at each of Ravin's two addresses. */
function Breach() {
  return (
    <g className={s.breach}>
      <path fill={ink("rift-deep")} stroke={ink("rift-lip")} strokeWidth={2}
        d="M-145 0L-84 -9L-91 -15L-36 -12L-48 -25L10 -14L63 -20L54 -13L127 -8L99 -4L148 0L81 8L86 13L22 11L43 22L-51 12L-41 19L-117 7L-90 4Z" />
      <path fill={ink("rift-cut")} d="M-144 0L-55 -6L-74 -11L0 -6L52 -12L39 -6L144 0L20 6L23 10L-101 4Z" />
      <path className={s.hot} d="M-149 0L-48 -2L-64 -6L9 -2L136 0L38 2L58 5L-63 2Z" />
      {seq(17, i => (
        <path key={i} className={s.filings} style={vars({ "--n": i % 5 })}
          d={`M${(i * 43) % 206 - 112} ${(i % 2 ? 1 : -1) * (8 + i * 7 % 24)}h${6 + i * 19 % 29}`} />
      ))}
    </g>
  );
}

function Sundered({ units, victim }: { units: string[]; victim?: SignatureOwner }) {
  const clip = useId();
  // Overlapping plumes share the same strip of sky in a crowded breach.
  const strokes = Math.min(19, Math.floor(76 / units.length));
  return (
    <g>
      <clipPath id={clip}><rect x={-150} width={300} height={180} /></clipPath>
      <path className={s.boundary} d="M-171 -149L-86 0H86L171 -149" />
      <g clipPath={`url(#${clip})`}>
        {units.map((unit, i) => (
          <g key={i} transform={`translate(${(i - (units.length - 1) / 2) * Math.min(64, 190 / units.length)} 0)`}>
            <g className={s.intruder} style={vars({ "--n": i % 3 })}>
              <Piece unit={unit} owner={victim} size={Math.min(73, 220 / units.length)} />
            </g>
          </g>
        ))}
      </g>
      <Breach />
      {units.map((unit, i) => (
        <g key={i} transform={`translate(${(i - (units.length - 1) / 2) * Math.min(64, 190 / units.length)} 0)`}>
          <g className={s.shredded} style={vars({ "--n": i % 3 })}>
            <g className={s.print}><Piece ghost unit={unit} owner={victim} size={Math.min(73, 220 / units.length)} /></g>
            {seq(strokes, k => (
              <path key={k} className={s.ash} stroke={ink(k % 3 ? "rift-ash" : "rift-spark")}
                style={shift(k * 53 % 69 - 34, -22 - k * 23 % 102)}
                d={`M${k * 17 % 36 - 23} -2h${4 + k * 39 % 24}`} strokeWidth={1 + k % 3} />
            ))}
          </g>
        </g>
      ))}
    </g>
  );
}

function Splicer({ unit, owner }: { unit: string; owner?: SignatureOwner }) {
  const clip = useId();
  return (
    <g>
      <clipPath id={clip}><rect x={-90} y={-145} width={180} height={145} /></clipPath>
      <g transform="translate(0 46)">
        <path d="M-110 -18L-72 26L0 40L72 26L110 -18L84 -14L61 8H-61L-84 -14Z" fill={ink("dock-body")} stroke={ink("dock-rim")} strokeWidth={2} />
        {[-1, 1].map(side => (
          <g key={side} transform={`scale(${side} 1)`}>
            {seq(5, i => <path key={i} d={`M${35 + i * 11} 20l10 -17`} stroke={ink("dock-lamp")} strokeWidth={4} />)}
          </g>
        ))}
        <Piece unit="sd" size={88} owner={owner} />
      </g>
      <g clipPath={`url(#${clip})`}>
        <g className={s.launch}>
          <path fill={ink("dock-jet")} opacity=".74" d="M-36 0L-32 99L-21 7L-9 135L0 24L19 128L22 2L29 90L38 0Z" />
          <Piece unit={unit} size={102} owner={owner} />
        </g>
      </g>
      <Breach />
    </g>
  );
}

/** The bow is perpendicular to the actual route, including on a rotated map.
 * The two ships take opposite banks. The thinner copies lag on the same path. */
function Passage({ from, to, units, owner, rally }: {
  from: Point; to: Point; units: string[]; owner?: SignatureOwner; rally: boolean;
}) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const distance = Math.hypot(dx, dy) || 1;
  return (
    <g transform={at(from)} data-rally={rally || undefined}>
      {units.map((unit, i) => {
        const reverse = !rally && i === 1;
        const direction = reverse ? -1 : 1;
        const spread = rally ? (i - (units.length - 1) / 2) * Math.min(47, 150 / units.length) : 0;
        const x = direction * dx - dy / distance * spread;
        const y = direction * dy + dx / distance * spread;
        const bow = rally ? spread * .42 : 72 * direction;
        const bx = -dy / distance * bow;
        const by = dx / distance * bow;
        return (
          <g key={i} transform={reverse ? `translate(${dx} ${dy})` : undefined}
            style={vars({ "--x": `${x}px`, "--y": `${y}px`, "--bx": `${bx}px`, "--by": `${by}px` })}>
            <path className={s.course} pathLength={1} d={`M0 0Q${x/2 + 2*bx} ${y/2 + 2*by} ${x} ${y}`} />
            {(rally ? [0] : [2, 1, 0]).map(copy => (
              <g key={copy} className={s.travel} style={vars({ "--n": rally ? i % 3 : copy })}>
                <g className={s.bank}>
                  <Piece unit={unit} owner={owner} ghost={copy > 0} size={rally ? 61 : 84} />
                </g>
              </g>
            ))}
          </g>
        );
      })}
    </g>
  );
}

function Standard({ flyLeft }: { flyLeft: boolean }) {
  return (
    <g>
      <g className={s.citadel}>
        <path fill={ink("spire-wall")} stroke={ink("spire-edge")} strokeWidth={2}
          d="M-112 71L-93 54L-93 24L-82 24L-82 36H-68V22H-52V49L-28 33L-23 12L-11 0L0 -64L11 0L23 12L28 33L52 49V22H68V36H82V24H93V54L112 71L0 94Z" />
        <path d="M-104 65L-34 60L0 -7L34 60L104 65L0 82Z" fill={ink("spire-ramp")} />
        <path d="M-89 45L-57 53M89 45L57 53M-20 23L0 -27L20 23" stroke={ink("spire-stripe")} strokeWidth={4} fill="none" />
        <path d="M0 -123V22" stroke={ink("spire-pole")} strokeWidth={6} />
        <path fill={ink("spire-finial")} d="M0 -146L9 -123L0 -112L-9 -123Z" />
      </g>
      <g transform={`translate(0 -112) scale(${flyLeft ? -1 : 1} 1)`}>
        <g className={s.standard}>
          <path fill={ink("spire-iron")} stroke={ink("spire-trim")} strokeWidth={3}
            d="M0 0Q34 -14 73 -2T139 -8L111 26L144 51Q111 63 77 53T0 60Z" />
          <path fill={ink("spire-fold")} d="M0 0Q36 -11 70 -3L61 49Q30 42 0 60ZM82 1L96 55L108 56L96 3Z" />
          <image href={assetUrl("/factions/bastion.png")} width={50} height={50} x={8} y={-1}
            transform={flyLeft ? "translate(66 0) scale(-1 1)" : undefined} />
        </g>
      </g>
      <g className={s.beacon}>
          {[-1,1].map(side => <path key={side} transform={`scale(${side} 1)`} fill={ink("spire-beacon")}
          d="M0 -126L104 -180L15 -119L126 -138L15 -112L98 -96Z" />)}
      </g>
    </g>
  );
}

/** The slit is common to the puppeteer and the parasite. It is never an Empyrean eye. */
function Veil() {
  return (
    <g className={s.veil}>
      <path fill={ink("veil-lid")} stroke={ink("veil-edge")} strokeWidth={2} d="M-79 4Q-34 2 0 -29Q34 2 79 4Q39 0 0 28Q-39 0 -79 4Z" />
      <path fill={ink("veil-light")} d="M-48 1Q0 -32 48 1Q0 34 -48 1" />
      <circle r={16} fill={ink("veil-iris")} />
      <path d="M0 -19Q-15 0 0 19Q15 0 0 -19" fill={ink("veil-slit")} />
      <circle cx={7} cy={-7} r={3.5} fill="white" />
    </g>
  );
}

function Parasite({ owner, victim, killed }: { owner?: SignatureOwner; victim?: SignatureOwner; killed: boolean }) {
  return (
    <g>
      <path d="M-140 24Q-83 5 -33 27T100 18Q38 66 -32 45T-140 24" fill={ink("veil-shadow")} />
      <g transform="translate(-84 -5)"><Piece unit="gf" size={62} owner={owner} /></g>
      <g transform="translate(-79 28) scale(.56)"><Veil /></g>
      <g className={killed ? s.host : undefined}>
        <Piece unit="gf" size={72} owner={victim} />
      </g>
      {["M-76 25C-32 53 -64 -58 -4 -21Q11 -20 1 4L-8 22",
        "M-72 30C-23 46 -63 -38 -3 -20L12 -7L18 17",
        "M-64 25C-27 4 -41 -60 -16 -52Q-2 -49 -4 -39L11 -52"].map((d,i) => (
        <g key={i} className={s.nerve} style={vars({ "--n": i })}>
          <path pathLength={1} d={d} stroke={ink("veil-nerve")} strokeWidth={i ? 3 : 7} />
          <path pathLength={1} d={d} stroke={ink("veil-vein")} strokeWidth={i ? 1.5 : 4} />
        </g>
      ))}
    </g>
  );
}

// The public loss groups all holders together. Use neutral sprites, not the controller's colour.
function Seethe({ units }: { units: string[] }) {
  return (
    <g>
      <g transform="translate(0 -93)"><Veil /></g>
      <ellipse className={s.tar} cy={32} rx={107} ry={34} fill={ink("veil-tar")} stroke={ink("veil-rim")} strokeWidth={2} />
      {units.map((unit,i) => {
        const x = (i - (units.length - 1) / 2) * Math.min(56, 179 / units.length);
        return (
          <g key={i} transform={`translate(${x} 0)`} style={vars({ "--n": i % 3 })}>
            <path className={s.thread} d={`M${-x} -93L0 -16`} pathLength={1} />
            <g className={s.sink}><Piece unit={unit} owner={{ color: "gray" }} size={Math.min(65, 189 / units.length)} /></g>
          </g>
        );
      })}
      {seq(13, i => (
        <g key={i} transform={`translate(${i * 43 % 171 - 83} ${34 + i * 17 % 15})`}>
          <g className={s.blister} style={vars({ "--n": i % 6 })}>
            <circle r={9 + i * 7 % 18} fill={ink("veil-blister")} stroke={ink("veil-skin")} strokeWidth={1.5} />
            <path d="M-7 0Q-5 -9 3 -6" fill="none" stroke={ink("veil-glint")} strokeWidth={2} />
          </g>
        </g>
      ))}
    </g>
  );
}

function Foundry({ owner, repair, cards }: { owner?: SignatureOwner; repair?: string[]; cards?: boolean }) {
  const clip = useId();
  const pieces = repair ?? ["pd"];
  const card = <image href={assetUrl("/player_area/cardback_action.jpg")} x={-34} y={-50} width={68} height={100} />;
  return (
    <g>
      <clipPath id={clip}><rect className={s.build} x={-64} y={-64} width={128} height={128} /></clipPath>
      <path fill={ink("forge-base")} stroke={ink("forge-rim")} strokeWidth={2} d="M-93 36L-40 12H40L93 36V49L41 69H-41L-93 49Z" />
      <path stroke={ink("forge-band")} strokeWidth={3} fill="none" d="M-93 39L-41 58H41L93 39M-68 37H68" />
      {[-1,1].map(side => (
        <g key={side} transform={`scale(${side} 1)`}>
          <path d="M74 30L101 12V-33L81 -52H56L78 -28Z" fill={ink("forge-arm")} stroke={ink("forge-edge")} strokeWidth={2} />
          {seq(6, i => <path key={i} d={`M84 ${-22 + i*7}h11`} stroke={ink("forge-lamp")} strokeWidth={3} />)}
        </g>
      ))}
      {cards ? (
        <>
          <g className={s.discard}>{card}</g>
          <g className={s.draw}>{card}</g>
        </>
      ) : (
        <>
          {repair && (
            <path className={s.fracture} d="M-12 -49L5 -12L-11 0L13 19L5 49" stroke={ink("forge-break")} fill="none" strokeWidth={6} />
          )}
          {pieces.map((unit, i) => (
            <g key={i} transform={`translate(${(i - (pieces.length - 1) / 2) * 124 / pieces.length} 0)`}>
              {repair && <g opacity=".35"><Piece unit={unit} size={110 / pieces.length} owner={owner} /></g>}
              <g clipPath={`url(#${clip})`}><Piece unit={unit} size={110 / pieces.length} owner={owner} /></g>
            </g>
          ))}
        </>
      )}
      <g className={s.fabricator}>
        {seq(54, i => (
          <rect key={i} className={s.grain} x={i*17 % 84 - 42} width={i % 6 + 2} height={i % 6 + 2}
            fill={ink(i % 3 ? "forge-dust" : "forge-spark")}
            style={vars({ "--x": `${(i%2 ? 1 : -1) * (63 + i * 37 % 52)}px`, "--y": `${i * 49 % 80 - 40}px`, "--n": i % 9 })} />
        ))}
        <path d="M-65 0L0 -3L65 0L0 3Z" fill={ink("forge-weld")} />
      </g>
    </g>
  );
}

function Crystal() {
  return (
    <g data-crystal="">
      <path d="M-34 -42L-21 -56H28L36 -45V40L22 55H-26L-34 46Z" fill={ink("plate-core")} stroke={ink("plate-edge")} strokeWidth={3} />
      <path d="M-34 -42L-21 -56H28L19 -46H-23V43L-34 46Z" fill={ink("plate-glint")} />
      <path d="M-23 43H21L36 31L22 55H-26Z" fill={ink("plate-base")} />
      <path d="M0 -36L23 -2L0 32L-19 -2ZM0 -28V25M-19 -2H23M-11 -15L12 12M-11 12L12 -15" fill="none" stroke={ink("plate-etch")} strokeWidth={1.7} />
      <circle r={6} cy={-2} fill={ink("plate-dot")} />
    </g>
  );
}

function Visionaria({ payer, outcome }: { payer?: Point; outcome?: string }) {
  return (
    <g>
      <g className={s.payment} style={shift(payer?.x ?? 0, payer?.y ?? 0)}>
        <path d="M-26 -34H23V34H-26Z" fill={ink("note-paper")} stroke="white" strokeWidth={2} />
        <circle cy={-8} r={13} fill={ink("note-wax")} stroke={ink("note-seal")} strokeWidth={3} />
        {[-1, 0, 1].map(i => (
          <g key={i} transform={`translate(${i*34} ${i === 0 ? 34 : 24})`}>
            <path fill={ink("goods-side")} stroke={ink("goods-rim")} strokeWidth={2} d="M0 -19L17 -10V10L0 19L-17 10V-10Z" />
            <path fill={ink("goods-face")} d="M0 -16L14 -9L0 -1L-14 -9ZM-14 -7L-2 0V15L-14 8Z" />
          </g>
        ))}
      </g>
      <g className={s.sea}>
        <ellipse rx={144} ry={42} fill={ink("sea-deep")} stroke={ink("sea-edge")} strokeWidth={2} />
        {seq(4,i => <ellipse key={i} rx={132 - i * 14} ry={35 - i*6} stroke={ink("sea-ripple")} opacity=".55" fill="none" />)}
      </g>
      <g className={s.archive}>
        <path d="M-94 4A94 94 0 0 1 94 4Q0 40 -94 4" fill={ink("archive-glass")} stroke={ink("archive-rim")} strokeWidth={3} />
        {[-1,1].map(side => (
          <g key={side} transform={`scale(${side} 1)`}>
            <path d="M0 -89Q64 -78 68 13M0 -89Q43 -70 36 18" fill="none" stroke={ink("archive-rib")} strokeWidth={5} />
            <path d="M0 -89Q66 -77 69 12M0 -89Q44 -70 37 19M0 -89V20" fill="none" stroke={ink("archive-edge")} strokeWidth={2} />
          </g>
        ))}
        <path d="M-100 -10Q0 21 100 -10L88 9Q0 36 -88 9Z" fill={ink("archive-base")} stroke={ink("archive-band")} strokeWidth={3} />
      </g>
      {outcome !== "payment" && outcome !== "research" && <g className={s.lift}><Crystal /></g>}
      {outcome !== "payment" && payer && <g className={s.copy} style={shift(payer.x, payer.y)}><Crystal /></g>}
    </g>
  );
}

/** One local coordinate system per run. Only the two-endpoint stories cross tiles. */
export function FactionFxMarks({ mark, run, targets }: { mark: Mark; run: HeroFxRun; targets: Tile[] }) {
  const id = useId();
  const [tile, second] = targets;
  if (!tile) return null;
  // The placement note supplies a display name and system, not a planet id.
  const name = run.detail?.match(/^places 1 PDS on (.+)$/)?.[1];
  const planet = run.planets?.find(p => p in tile.planets) ??
    (name && Object.keys(tile.planets).find(p => (getPlanetData(p)?.name ?? p) === name));
  const origin = markPoint(tile, planet);
  const end = second && center(second);
  const owner = run.color ? { color: run.color, faction: run.faction } : undefined;
  const victim = run.victim?.color ? { color: run.victim.color, faction: run.victim.faction } : undefined;
  const counts = run.units?.[0]?.units ?? run.lost ?? {};
  const units = signatureUnits(mark === "sundered" || mark === "seethe" ? visibleLosses(counts) : counts) ?? [];
  const repairs = mark === "nanomachines" && run.detail === "repair";
  const crossing = mark === "icon" || mark === "mirrorswap";
  // The home hex's lower edge faces the arriving fleet.
  const start = mark === "sundered" ? { x: origin.x, y: origin.y + 149 } : origin;
  return (
    <g data-faction-fx={mark} className={s.scene}>
      <radialGradient id={id}>
        <stop stopColor={ink("ink-core")} /><stop offset=".54" stopColor={ink("ink-mid")} stopOpacity=".96" />
        <stop offset=".82" stopColor={ink("ink-edge")} stopOpacity=".7" /><stop offset="1" stopColor={ink("ink-edge")} stopOpacity="0" />
      </radialGradient>
      {repairs ? targets.map(target => {
        const groups = run.units?.filter(u => u.position === target.position) ?? [];
        const pieces = groups.flatMap(u => signatureUnits(u.units) ?? []);
        const zone = groups[0]?.planet;
        const point = markPoint(target, zone && groups.every(u => u.planet === zone) ? zone : undefined);
        return (
          <g key={target.position} transform={at(point)}>
            <circle r={175} fill={`url(#${id})`} />
            <Foundry owner={owner} repair={pieces} />
          </g>
        );
      }) : [start, end].map((p,i) => p && <circle key={i} transform={at(p)} r={175} fill={`url(#${id})`} />)}
      <g transform={at(start)}>
        {mark === "sundered" && <Sundered units={units} victim={victim} />}
        {mark === "mirrorswap" && <Breach />}
        {mark === "subatomic" && units[0] && <Splicer unit={units[0]} owner={owner} />}
        {mark === "parasite" && <Parasite owner={owner} victim={victim} killed={!!run.lost?.infantry} />}
        {mark === "seethe" && <Seethe units={units} />}
        {mark === "nanomachines" && !repairs && <Foundry owner={owner} cards={run.detail === "cards"} />}
        {mark === "visionaria" && <Visionaria outcome={run.detail} payer={end && { x: end.x - start.x, y: end.y - start.y }} />}
      </g>
      {end && crossing && (
        <>
          <g transform={at(end)}>{mark === "icon" ? <Standard flyLeft={start.x > end.x} /> : <Breach />}</g>
          <Passage from={start} to={end} units={units} owner={owner} rally={mark === "icon"} />
        </>
      )}
    </g>
  );
}
