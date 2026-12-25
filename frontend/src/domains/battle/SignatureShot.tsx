import type { CSSProperties } from "react";
import { getUnitData } from "@/entities/lookup/units";
import fx from "./SignatureShot.module.css";

export const WEAPONS = [
  "naaz_mech", "naaz_mech_space", "naaz_voltron", "nomad_flagship", "nomad_flagship2",
] as const;
export type Weapon = (typeof WEAPONS)[number];

// BattleUnit sends the resolved card's name, not its id. In particular all three
// Eidolons have the same base type AND sprite, and Maximum fights on both surfaces.
export function weaponOf({ baseType, name }: { baseType: string; name: string }) {
  if (baseType !== "flagship" && baseType !== "mech") return;
  return WEAPONS.find((id) => {
    const unit = getUnitData(id);
    return unit?.baseType === baseType && unit.name === name;
  });
}

type Shot = {
  weapon: Weapon;
  x1: number;
  y1: number;
  len: number;
  angle: number;
  delayMs: number;
  travelMs: number;
  hit: boolean;
  afb?: boolean;
};

// cardLore.ts: the cockpit pair's railgun, blue Z-Grav jets, four frames locked
// together, and Memoria tracking targets before launch. The sights are temporal
// echoes, not extra rounds. Only the single moving tip reaches the hit point.
export function SignatureShot({ weapon, x1, y1, len, angle, delayMs, travelMs, hit, afb }: Shot) {
  const future = weapon === "nomad_flagship" || weapon === "nomad_flagship2";
  const upgrade = weapon === "nomad_flagship2";
  const maximum = weapon === "naaz_voltron";
  const orbital = weapon === "naaz_mech_space";
  const stations = upgrade ? 5 : future ? 2 : maximum ? 4 : 3;
  return (
    <span
      aria-hidden="true"
      className={fx.track}
      data-weapon={weapon}
      data-hit={hit || undefined}
      data-afb={afb || undefined}
      style={{
        left: x1, top: y1, width: len, transform: `rotate(${angle}deg)`,
        "--fire": `${delayMs}ms`, "--flight": `${travelMs}ms`,
      } as CSSProperties}
    >
      <span className={fx.wake} />
      {Array.from({ length: stations }, (_, i) => {
        const x = (i + 1) / (stations + 1);
        return (
          <svg key={i} className={fx.station} viewBox="-50 -50 100 100"
            style={{ left: `${100 * x}%`, "--pass": future ? 0.7 * (1 - x) : x } as CSSProperties}>
            {future ? (
              <>
                <circle r="33" strokeDasharray="49 3" />
                <circle r="26" strokeDasharray="1 4" strokeWidth="5" />
                <path d="M0 -43V-28 M0 43V28 M-42 0H-27 M42 0H27" stroke="white" />
                {upgrade && <path d="M-21 -12L0 -24L21 -12V12L0 24L-21 12Z" />}
              </>
            ) : orbital ? (
              <path d="M-33 0Q-4 -46 7 0T34 0 M-33 0Q-4 46 7 0T34 0" />
            ) : maximum ? (
              <path d="M0 -44L44 0L0 44L-44 0Z M0 -32L32 0L0 32L-32 0Z" />
            ) : (
              <path d="M-16 -23L6 -8H-9 M-16 23L6 8H-9" strokeWidth="5" />
            )}
          </svg>
        );
      })}
      <span className={fx.tip}>
        <svg viewBox="-160 -48 162 96">
          {maximum ? (
            <path fill="currentColor" d="M-160 -44L-18 -10L0 0L-18 10L-160 44L-73 10L-151 17L-40 0L-151 -17L-73 -10Z" />
          ) : future ? (
            <path fill="currentColor" d="M-155 0L-90 -4L-67 0L-40 -9L0 0L-40 9L-67 0L-90 4Z" />
          ) : (
            <path fill="currentColor" d="M-131 -11L-12 -6L0 0L-12 6L-131 11L-51 0Z" />
          )}
          <path fill="white" d="M-115 0L-22 -3L0 0L-22 3Z" />
        </svg>
      </span>
      {hit && <span className={fx.strike} />}
    </span>
  );
}
