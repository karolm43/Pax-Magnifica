import { useEffect, type CSSProperties } from "react";

import { SignatureGlyph } from "@/shared/ui/SignatureMarks/SignatureMarks";
import { asyncOfBase } from "@/domains/movement/routeTypes";
import { playBattleSound, preloadBattleSounds } from "./battleSound";
import { BATTLE_MARKS, battleAnchorSide, useBattleSignatureFx } from "./battleSignatureStore";
import fx from "./BattleSignatureFx.module.css";

/**
 * In-battle faction signatures (RULES.md 64.5, block F2) - the mark is drawn over the battle
 * FIELD, anchored to a fleet panel (the owner's or the opponent's) or the middle between them.
 * Presentation only: the engine already resolved the ability; this layer waits for
 * `useBattleSignatureFx` (started by `KeyMomentStage`) and never touches battle state.
 *
 * The drawings are the shared signature glyphs (`shared/ui/SignatureMarks`) - the same visual
 * language as the map marks. A glyph faces +x (towards the enemy): a mark on the defender's own
 * panel, or a "foe" mark on the attacker's panel, is mirrored so it still faces the right way.
 */

function vars(v: Record<string, string | number>): CSSProperties {
  return v as CSSProperties;
}

/** Mark names for guards/tests: every battle recipe's `mark` must be here. */
export { BATTLE_MARKS };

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
  const anchor = run.recipe.battle.anchor;
  const side = battleAnchorSide(run.faction, anchor, attackerFaction, defenderFaction);
  // The enemy of the panel the mark sits on is to its left on the right panel ("self") and on the
  // left panel for a mark that hits the owner's opponent ("foe").
  const mirror = side !== "center" && (side === "right") !== (anchor === "foe");
  // What the note says the signature placed (Indoctrination's infantry or mech) and whose piece it
  // took (the rival's infantry sprite, RULES.md 64.5); without the fields the glyph keeps its own.
  const units = run.units
    ? Object.entries(run.units).flatMap(([base, count]) =>
        Array.from({ length: Math.max(0, count) }, () => asyncOfBase(base)),
      )
    : undefined;
  const owner = run.color
    ? { color: run.color, faction: run.faction, units }
    : undefined;
  // The units the signature destroyed or captured (Exotrireme II, Devour, RULES.md 64.5): the
  // glyph draws those sprites where its plain silhouette stood; absent = an old entry.
  const lost = run.lost
    ? Object.entries(run.lost).flatMap(([base, count]) =>
        Array.from({ length: Math.max(0, count) }, () => asyncOfBase(base)),
      )
    : undefined;
  const rival = run.victim?.color
    ? { color: run.victim.color, faction: run.victim.faction, units: run.hitShip ? [asyncOfBase(run.hitShip)] : lost }
    : undefined;
  return (
    <div
      className={fx.layer}
      data-mark={run.recipe.mark}
      data-side={side}
      aria-hidden="true"
      style={vars({
        "--tone": run.recipe.tone ?? run.color ?? "255 255 255",
        "--ms": `${run.recipe.ms}ms`,
        "--fx-ms": `${run.recipe.ms}ms`,
      })}
    >
      {run.recipe.dim ? <i key={`dim-${run.id}`} className={fx.dim} style={vars({ "--dim": run.recipe.dim })} /> : null}
      <div key={run.id} className={fx.anchor} data-side={side}>
        <svg className={fx.mark} viewBox="-200 -150 400 300" preserveAspectRatio="xMidYMid meet">
          <SignatureGlyph
            name={run.recipe.mark}
            mirror={mirror}
            owner={owner}
            rival={rival}
          />
        </svg>
      </div>
    </div>
  );
}
