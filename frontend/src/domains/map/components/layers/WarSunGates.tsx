import { useEffect, type CSSProperties } from "react";
import { playBattleSound, preloadBattleSounds } from "@/domains/battle/battleSound";
import { getUnitSpriteDimensions } from "@/entities/data/renderedSpriteDimensions";
import type { MapFlightEffect } from "@/entities/replay/types";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import { protoWarSunLevel, resolveFactionUnit } from "@/shared/ui/Unit/factionUnit";
import { useGameData } from "@/state/useGameContext";
import classes from "./WarSunGates.module.css";

export type GateEffectKind = "gateIn" | "gateOut";
export type GateEffect = MapFlightEffect & { kind: GateEffectKind };

export function isGateEffect(effect: MapFlightEffect): effect is GateEffect {
  return effect.kind === "gateIn" || effect.kind === "gateOut";
}

const FALLBACK_SIZE = 65;
const GATE_GAIN = 0.45;

/**
 * Gates a war sun travels through on the board (live move and history replay), the board version
 * of its arrival in the battle window: the same tall indigo slit, or the molten star forge of the
 * Prototype War Sun. Timing comes from `flightPath.ts` (`GATE_*`). The gates sit directly among
 * the tiles, above planets and below every unit token; the war sun itself is drawn higher, in the
 * transition layer. The sound plays once per move.
 */
export function WarSunGates({
  effects,
  replayKey,
}: {
  effects: GateEffect[];
  replayKey: number;
}) {
  const players = useGameData()?.playerData;
  const opensAt = effects.length > 0 ? Math.min(...effects.map((e) => e.delayMs)) : null;

  useEffect(() => {
    if (opensAt === null || prefersReducedMotion()) return;
    preloadBattleSounds();
    const timer = window.setTimeout(
      () => playBattleSound("warSunEnter", { gain: GATE_GAIN }),
      opensAt,
    );
    return () => window.clearTimeout(timer);
  }, [opensAt, replayKey]);

  const sprite = getUnitSpriteDimensions("ws");
  const size = sprite ? Math.max(sprite.width, sprite.height) : FALLBACK_SIZE;
  // Prototype War Sun I/II from the owner's `unitsOwned` (T-0145, rule U1 resolver).
  const protoOf = (faction: string | undefined) =>
    faction === undefined
      ? null
      : protoWarSunLevel(
          resolveFactionUnit("ws", faction, players?.find((player) => player.faction === faction)),
        );

  return effects.map((effect, index) => (
    <span
      key={`${replayKey}-gate-${index}`}
      aria-hidden="true"
      data-gate={effect.kind}
      data-proto={protoOf(effect.faction) ?? undefined}
      className={classes.gate}
      style={
        {
          left: effect.x,
          top: effect.y,
          "--sun": `${size}px`,
          "--gate-delay": `${effect.delayMs}ms`,
          "--gate-duration": `${effect.durationMs}ms`,
        } as CSSProperties
      }
    />
  ));
}
