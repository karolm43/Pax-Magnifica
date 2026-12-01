import { useEffect, type CSSProperties } from "react";

import { playBattleSound, preloadBattleSounds } from "./battleSound";
import {
  BATTLE_MARKS,
  battleAnchorSide,
  useBattleSignatureFx,
  type BattleFxMark,
  type BattleFxRun,
} from "./battleSignatureStore";
import fx from "./BattleSignatureFx.module.css";

/**
 * In-battle faction signatures (RULES.md 64.5, block F2) - the mark is drawn over the battle
 * FIELD, anchored to a fleet panel (the owner's or the opponent's) or the middle between them.
 * Presentation only: the engine already resolved the ability; this layer waits for
 * `useBattleSignatureFx` (started by `KeyMomentStage`) and never touches battle state.
 *
 * Nothing here uses images or new sound assets: SVG drawings, `--tone` from the recipe and
 * `battleSound` samples, like every other board effect.
 */

function vars(v: Record<string, string | number>): CSSProperties {
  return v as CSSProperties;
}

const RAIDERS = 3;
const CASINGS = 3;
const LANCES = 3;
const CLAWS = 3;

/** Mentak Ambush: raiders uncloak out of an asteroid shadow at the screen edge and fire first. */
function Ambush() {
  return (
    <>
      <rect className={fx.shadowband} x="0" y="30" width="150" height="240" />
      {Array.from({ length: RAIDERS }, (_, i) => (
        <g key={i} className={fx.raider} style={vars({ "--i": i })}>
          <path d="M 40 0 L 86 26 L 40 52 L 54 26 Z" />
          <circle className={fx.raiderGlow} cx="58" cy="26" r="18" />
        </g>
      ))}
      {Array.from({ length: LANCES }, (_, i) => (
        <line key={i} className={fx.shot} x1="96" y1={92 + i * 58} x2="330" y2={78 + i * 58} />
      ))}
      {Array.from({ length: LANCES }, (_, i) => (
        <circle key={i} className={fx.shotImpact} cx="330" cy={78 + i * 58} r="9" />
      ))}
    </>
  );
}

/** Letnev Munitions Reserves: the spent casings eject and the chosen dice are reloaded. */
function Munitions() {
  return (
    <>
      <circle className={fx.chamber} cx="150" cy="150" r="74" />
      {Array.from({ length: CASINGS }, (_, i) => (
        <rect
          key={i}
          className={fx.casing}
          x="150"
          y="140"
          width="10"
          height="26"
          rx="3"
          style={vars({ "--i": i })}
        />
      ))}
      {Array.from({ length: 2 }, (_, i) => (
        <g key={i} className={fx.reloaded} style={vars({ "--i": i })}>
          <rect x={210 + i * 62} y="124" width="46" height="46" rx="9" />
          <circle cx={233 + i * 62} cy="147" r="6" />
        </g>
      ))}
      <path className={fx.reloadFlash} d="M 120 150 L 300 150" />
    </>
  );
}

/** Sardakk Exotrireme II: the ram - claw slashes across the enemy ships, they crumple. */
function Exotrireme() {
  return (
    <>
      {Array.from({ length: CLAWS }, (_, i) => (
        <path
          key={i}
          className={fx.claw}
          d={`M ${110 + i * 26} 40 Q ${230 + i * 26} 150 ${120 + i * 26} 262`}
          style={vars({ "--i": i })}
        />
      ))}
      {Array.from({ length: 2 }, (_, i) => (
        <g key={i} className={fx.crumple} style={vars({ "--i": i })}>
          <path d="M 250 96 L 336 130 L 250 164 Z" />
          <path d="M 250 168 L 336 202 L 250 236 Z" />
        </g>
      ))}
      <circle className={fx.ramFlash} cx="300" cy="166" r="26" />
    </>
  );
}

/** Jol-Nar J.N.S. Hylarim: a natural 9/10 die flares blue and splits into three lances. */
function Hylarim() {
  return (
    <>
      <rect className={fx.die} x="150" y="110" width="80" height="80" rx="14" />
      <circle className={fx.pip} cx="178" cy="138" r="7" />
      <circle className={fx.pip} cx="202" cy="162" r="7" />
      <circle className={fx.pip} cx="178" cy="186" r="7" />
      <circle className={fx.dieFlash} cx="190" cy="150" r="52" />
      {Array.from({ length: LANCES }, (_, i) => (
        <line
          key={i}
          className={fx.lance}
          x1="228"
          y1="150"
          x2={352}
          y2={92 + i * 58}
          style={vars({ "--i": i })}
        />
      ))}
      {Array.from({ length: 2 }, (_, i) => (
        <circle key={i} className={fx.echo} cx="190" cy="150" r="46" style={vars({ "--i": i })} />
      ))}
    </>
  );
}

const DRAW: Record<BattleFxMark, () => React.ReactElement> = {
  ambush: Ambush,
  munitions: Munitions,
  exotrireme: Exotrireme,
  hylarim: Hylarim,
};

/** Mark names for guards/tests: every recipe's `mark` must be here. */
export { BATTLE_MARKS };

function sidesOf(
  run: BattleFxRun,
  attackerFaction: string,
  defenderFaction: string,
): "left" | "right" | "center" {
  return battleAnchorSide(run.faction, run.recipe.battle.anchor, attackerFaction, defenderFaction);
}

/**
 * The layer itself: mounted inside the battle field, above the fleet panels (`z-index: 4`), below
 * the dice. It plays the recipe's sounds once per run and disappears when the stage stops it.
 */
export function BattleSignatureFx({
  attackerFaction,
  defenderFaction,
}: {
  attackerFaction: string;
  defenderFaction: string;
}) {
  const run = useBattleSignatureFx((s) => s.run);

  useEffect(() => {
    if (!run) return;
    const sounds = run.recipe.sounds ?? [];
    if (sounds.length === 0) return;
    preloadBattleSounds();
    const timers = sounds.map(({ at, name, ...opts }) =>
      window.setTimeout(() => playBattleSound(name, opts), at),
    );
    return () => timers.forEach((timer) => window.clearTimeout(timer));
  }, [run]);

  if (!run) return null;
  const Draw = DRAW[run.recipe.mark];
  const side = sidesOf(run, attackerFaction, defenderFaction);
  return (
    <div
      className={fx.layer}
      data-mark={run.recipe.mark}
      data-side={side}
      aria-hidden="true"
      style={vars({
        "--tone": run.recipe.tone ?? run.color ?? "255 255 255",
        "--ms": `${run.recipe.ms}ms`,
      })}
    >
      {run.recipe.dim ? (
        <i className={fx.dim} style={vars({ "--dim": run.recipe.dim })} />
      ) : null}
      <div className={fx.anchor} data-side={side}>
        <svg className={fx.mark} viewBox="0 0 400 300" preserveAspectRatio="xMidYMid meet">
          <Draw />
        </svg>
      </div>
    </div>
  );
}
