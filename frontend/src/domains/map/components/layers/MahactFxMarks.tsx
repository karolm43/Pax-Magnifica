import { useId, type CSSProperties } from "react";
import type { Tile } from "@/entities/game/types";
import { Piece } from "@/shared/ui/SignatureMarks/SignatureMarks";
import type { HeroFxRun } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import { shapeCentre } from "./CreussFxMarks";
import s from "./MahactFx.module.css";

const series = (length: number) => Array.from({ length }, (_, i) => i);

function MahactFxDefs({ id }: { id: string }) {
  return (
    <defs>
      <linearGradient id={`${id}-gold`} x2=".8" y2="1">
        <stop stopColor="#fff8b6" /><stop offset=".18" stopColor="#c37228" />
        <stop offset=".35" stopColor="#ffde7d" /><stop offset=".52" stopColor="#fffcce" />
        <stop offset=".54" stopColor="#bc6828" /><stop offset="1" stopColor="#451125" />
      </linearGradient>
      <radialGradient id={`${id}-fire`}>
        <stop stopColor="#fffde1" /><stop offset=".12" stopColor="#ffb02e" />
        <stop offset=".36" stopColor="#ee1639" stopOpacity=".88" />
        <stop offset="1" stopColor="#540029" stopOpacity="0" />
      </radialGradient>
    </defs>
  );
}

/** The outstretched hand of Airo Shir Aur (cardLore.ts:22). Each joint is a
 * separate plate. The last finger straightens just as the ships pull back. */
function Archon({ gold, fire }: { gold: string; fire: string }) {
  return (
    <g className={s.archon}>
      <circle r="175" fill={fire} />
      <g className={s.sun}>
        {series(36).map((i) => (
          <path key={i} transform={`rotate(${10 * i})`} fill={gold}
            d={`M-3 -86L0 -${i % 3 ? 121 : 166}L3 -86Z`} />
        ))}
        <circle r="90" fill="#250b22" stroke="#ffe199" strokeWidth="2" />
        <circle r="82" fill="none" stroke="#c95139" strokeWidth="5" strokeDasharray="1 5" />
      </g>
      <g className={s.hand} fill={gold} stroke="#4d1720" strokeWidth="2">
        <path d="M-32 58L-53 126L0 155L53 126L32 58Z" />
        {series(3).map((i) => (
          <path key={i} transform={`translate(0 ${i * 13})`} d="M-42 68L0 86L42 68L40 81L0 98L-40 81Z" />
        ))}
        {[-37, -13, 12, 36].map((x, i) => (
          <g key={x} transform={`translate(${x} -25) rotate(${x * .44})`}>
            <g className={s.finger} style={{ animationDelay: `${410 + i * 120}ms` }}>
              <path d="M-11 0L-10 -38L0 -44L10 -38L11 0L0 8Z" />
              <path d="M-10 -42L-8 -66L0 -73L8 -66L10 -42L0 -47Z" />
              <path d={`M-8 -70L0 -${[98, 116, 105, 85][i]}L8 -70L0 -76Z`} />
              <path d="M0 -36V-7M0 -62V-51" stroke="#fff6ad" />
            </g>
          </g>
        ))}
        <path d="M-45 38L-73 7L-85 -27L-65 -20L-53 -3L-32 3Z" />
        <path d="M-49 -27L0 -16L49 -27L45 22L29 64L0 79L-31 63L-50 22Z" />
        <path fill="#500f23" d="M-39 -12L0 0L39 -12L31 24L0 62L-31 24Z" />
        <path d="M-33 10L0 24L33 10L0 49Z" />
        <path fill="#fff394" d="M0 -9L15 12L0 37L-15 12Z" />
        <path fill="#c70939" d="M0 -2L8 12L0 29L-8 12Z" />
      </g>
      <path className={s.flare} fill="#fffad1" d="M-173 12L-7 6L0 -89L7 6L173 12L7 18L0 87L-7 18Z" />
    </g>
  );
}

export function BenedictionMark({ from, to, moved }: { from: Tile; to: Tile; moved?: HeroFxRun["victim"] }) {
  const id = useId();
  const gold = `url(#${id}-gold)`;
  const fire = `url(#${id}-fire)`;
  const a = shapeCentre(from);
  const b = shapeCentre(to);
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const angle = Math.atan2(dy, dx) * 180 / Math.PI;
  const length = Math.hypot(dx, dy);
  const owner = moved?.color ? { faction: moved.faction, color: moved.color } : undefined;
  const fleet = owner && (to.unitsByFaction[owner.faction ?? ""] ?? to.unitsByFaction[owner.color]);
  // The destination contains the survivors, not the pre-rift fleet. Group stacks
  // so even very large fleets fit through the gap between the blades.
  const ships = fleet?.filter((u) => u.entityType === "unit" && u.count > 0) ?? [];
  return (
    <g data-mark="benediction" className={s.scene}>
      <MahactFxDefs id={id} />
      <g data-origin={from.position} transform={`translate(${a.x} ${a.y})`}>
        <Archon gold={gold} fire={fire} />
        <g transform={`rotate(${angle})`} style={{ "--distance": `${length}px` } as CSSProperties}>
          {[-1, 0, 1].map((i) => (
            <path key={i} className={s.command} pathLength="1" fill="none"
              stroke={i ? "#ffb84c" : "#ffffda"} strokeWidth={i ? 2 : 5}
              d={`M0 0 Q${length / 2} ${i * 92} ${length} 0`} />
          ))}
          {ships.map(({ entityId, count }, i) => (
            <g key={entityId} className={s.flight} data-faction={owner?.faction}
              style={{ animationDelay: `${1160 + i * 48}ms` }}>
              <g transform={`translate(${-38 * Math.floor(i / 3)} ${(i % 3 - (Math.min(3, ships.length) - 1) / 2) * 46})`}>
                <path className={s.wake} d="M-146 0L-16 -5V5Z" fill="#ffb040" />
                <Piece owner={owner} unit={entityId} size={56} heading={135} />
                {count > 1 && <text transform={`rotate(${-angle})`} x="16" y="21" className={s.label}>×{count}</text>}
              </g>
            </g>
          ))}
        </g>
      </g>
      <g data-target={to.position} transform={`translate(${b.x} ${b.y})`}>
        <circle className={s.light} r="230" fill={fire} />
        <g className={s.prison} data-prison>
          {series(6).map((i) => (
            <g key={i} transform={`rotate(${i * 60})`}>
              <g className={s.blade}>
                <path fill="#2b0c22" stroke="#ffd681" strokeWidth="2" d="M-76 -112L-38 -142L0 -131L38 -142L76 -112L44 -83L0 -72L-44 -83Z" />
                <path fill={gold} d="M-72 -111L-37 -137L0 -117L37 -137L72 -111L0 -88Z" />
                <path fill="#891128" d="M-59 -111L0 -101L59 -111L0 -83Z" />
                <path fill={gold} stroke="#ffe09b" d="M0 -164L19 -116L0 -62L-19 -116Z" />
                <path fill="#c31534" d="M0 -145L9 -116L0 -84L-9 -116Z" />
                <path fill="#ffeda4" d="M0 -132L3 -115L0 -96L-3 -115Z" />
              </g>
            </g>
          ))}
        </g>
        <g className={s.shock} fill="none" stroke="#ffe594">
          <circle r="103" strokeWidth="4" /><circle r="96" />
          {series(48).map((i) => <path key={i} transform={`rotate(${i * 7.5})`} d={`M0 -104V-${108 + i * 19 % 41}`} />)}
        </g>
        <g className={s.seal}>
          <path d="M-104 74H104L78 102H-78Z" fill="#250b19" stroke="#fddc8c" />
          <text y="94" textAnchor="middle" className={s.label} letterSpacing="3">NO RETREAT</text>
        </g>
      </g>
    </g>
  );
}
