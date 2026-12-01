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

const seq = <T,>(n: number, f: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => f(i));

const RAIDERS = 3;
const CASINGS = 3;
const LANCES = 3;
const CLAWS = 3;
const MOTES = 7;
const TENDRILS = 5;
const REWIND_DICE = 3;
const RAID_SHIPS = 4;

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

/**
 * Nekro Technological Singularity: the destroyed unit dissolves into a red data stream that
 * climbs out of it, and a technology chip glitches into existence over the wreck.
 */
function Singularity() {
  return (
    <>
      <path className={fx.dissolveHull} d="M 96 118 L 196 150 L 96 182 Z" />
      {Array.from({ length: MOTES }, (_, i) => (
        <circle
          key={i}
          className={fx.mote}
          cx="150"
          cy="150"
          r="4"
          style={vars({ "--i": i })}
        />
      ))}
      <g className={fx.techChip}>
        <rect x="226" y="126" width="64" height="48" rx="7" />
        <line x1="240" y1="150" x2="276" y2="150" />
        <line x1="240" y1="162" x2="266" y2="162" />
      </g>
      <rect className={fx.glitchBand} x="214" y="130" width="90" height="6" />
    </>
  );
}

/**
 * Cabal Devour: a red maw opens instead of the explosion; the destroyed ship is dragged in and
 * shrinks to nothing.
 */
function DevourMaw() {
  return (
    <>
      <circle className={fx.mawHalo} cx="210" cy="152" r="86" />
      <circle className={fx.mawCore} cx="210" cy="152" r="34" />
      {Array.from({ length: TENDRILS }, (_, i) => (
        <path
          key={i}
          className={fx.mawTendril}
          d={`M 210 152 C ${250 + i * 12} ${110 + i * 18} ${268 + i * 8} ${190 - i * 8} ${232 + i * 16} ${206 - i * 12}`}
          style={vars({ "--i": i })}
        />
      ))}
      <path className={fx.prey} d="M 120 118 L 196 152 L 120 186 Z" />
    </>
  );
}

/**
 * Nomad The Thundarian: time ripples over the whole combat - the dice fly back up out of the
 * table and the round counter unwinds.
 */
function Rewind() {
  return (
    <>
      {Array.from({ length: 3 }, (_, i) => (
        <circle key={i} className={fx.timeRing} cx="200" cy="150" r="96" style={vars({ "--i": i })} />
      ))}
      <path className={fx.counterArc} d="M 168 96 A 62 62 0 1 0 232 96" />
      <path className={fx.counterArrow} d="M 232 96 L 219 84 M 232 96 L 219 108" />
      {Array.from({ length: REWIND_DICE }, (_, i) => (
        <rect
          key={i}
          className={fx.rewindDie}
          x={140 + i * 46}
          y="196"
          width="30"
          height="30"
          rx="6"
          style={vars({ "--i": i })}
        />
      ))}
    </>
  );
}

/**
 * Argent Raid Formation: the AFB salvo strafes in a V-formation and the spill-over hits crack
 * the armour of the sustain ships.
 */
function Raid() {
  return (
    <>
      {Array.from({ length: RAID_SHIPS }, (_, i) => (
        <g key={i} className={fx.raider} style={vars({ "--i": i })}>
          <path d="M 60 0 L 106 24 L 60 48 L 74 24 Z" />
          <line className={fx.raidTrail} x1="-46" y1="24" x2="-6" y2="24" />
        </g>
      ))}
      {Array.from({ length: 2 }, (_, i) => (
        <g key={i} className={fx.armourCrack} style={vars({ "--i": i })}>
          <path d="M 250 110 L 276 134 L 262 152 L 288 168" />
          <path d="M 268 104 L 286 126 L 272 144" />
        </g>
      ))}
    </>
  );
}

function Splicer() {
  return (
    <>
      <ellipse className={fx.spTear} cx="118" cy="150" rx="26" ry="78" />
      {seq(2, (i) => (
        <ellipse
          key={i}
          className={fx.spRift}
          cx="118"
          cy="150"
          rx="17"
          ry="54"
          style={vars({ "--i": i })}
        />
      ))}
      <line className={fx.spBolt} x1="142" y1="150" x2="330" y2="150" />
      <circle className={fx.spImpact} cx="330" cy="150" r="15" />
    </>
  );
}

const DRAW: Record<BattleFxMark, () => React.ReactElement> = {
  ambush: Ambush,
  munitions: Munitions,
  exotrireme: Exotrireme,
  hylarim: Hylarim,
  singularity: Singularity,
  devourmaw: DevourMaw,
  rewind: Rewind,
  raid: Raid,
  splicer: Splicer,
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
