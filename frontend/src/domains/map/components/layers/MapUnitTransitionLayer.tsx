import { UnitStack } from "@/domains/map/components/UnitStack";
import { useGameData, useMapReplay } from "@/state/useGameContext";
import { useResolveColorAlias } from "../hooks/useResolveColorAlias";
import classes from "./MapUnitTransitionLayer.module.css";
import { CommandCounter } from "@/domains/map/components/CommandCounter";
import { ControlToken } from "@/shared/ui/ControlToken";
import { useEffect, useMemo, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { playBattleSound, preloadBattleSounds } from "@/domains/battle/battleSound";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import type { FlightEffectKind } from "@/entities/replay/flightPath";
import { WarSunGates, isGateEffect, type GateEffectKind } from "./WarSunGates";
import { DockForge } from "./DockForge";
import { forgeLookFor, planDockForges } from "@/entities/replay/dockForges";
import { planMapReplaySounds } from "./mapReplaySounds";
import type { MapCombatLaser, MapFlightEffect } from "@/entities/replay/types";

const TOKEN_KIND_CLASS = {
  activation: classes.commandTokenPlacement,
  added: classes.commandTokenAdded,
  removed: classes.commandTokenRemoved,
};

function tokenTimingStyle(token: {
  x: number;
  y: number;
  delayMs: number;
  durationMs: number;
}) {
  return {
    left: token.x,
    top: token.y,
    "--command-delay": `${token.delayMs}ms`,
    "--command-duration": `${token.durationMs}ms`,
  } as CSSProperties;
}

const EFFECT_CLASS = {
  wormholeIn: classes.wormholeIn,
  wormholeOut: classes.wormholeOut,
  portalIn: classes.portalIn,
  portalOut: classes.portalOut,
  breachIn: classes.breachIn,
  breachOut: classes.breachOut,
  riftWarp: classes.riftWarp,
  nebulaDamp: classes.nebulaDamp,
  asteroidDust: classes.asteroidDust,
  supernovaFlare: classes.supernovaFlare,
  gravityDrive: classes.gravityDrive,
  cannonFlash: classes.cannonFlash,
  cannonImpact: classes.cannonImpact,
  blackHole: classes.blackHole,
} satisfies Record<Exclude<FlightEffectKind, GateEffectKind>, string>;

const LASER_COLOR = {
  attacker: "#67e8f9",
  defender: "#fb7185",
  cannon: "#fbbf24",
} as const;

/**
 * One board effect of a replay (wormhole swirl, anomaly pulse, Space Cannon flash...). Gates are
 * drawn by `WarSunGates`. `data-look` = a U1 faction unit look (Hel-Titan cannon, T-0144).
 */
export function MapFlightEffectMark({ effect }: { effect: MapFlightEffect }) {
  if (effect.kind === "gateIn" || effect.kind === "gateOut") return null;
  return (
    <span
      className={`${classes.flightEffect} ${EFFECT_CLASS[effect.kind]}`}
      data-look={effect.look}
      style={
        {
          left: effect.x,
          top: effect.y,
          "--effect-delay": `${effect.delayMs}ms`,
          "--effect-duration": `${effect.durationMs}ms`,
        } as CSSProperties
      }
    />
  );
}

/** One combat laser / Space Cannon bolt of a replay; `data-look` as above. */
export function MapLaser({ laser }: { laser: MapCombatLaser }) {
  const deltaX = laser.toX - laser.fromX;
  const deltaY = laser.toY - laser.fromY;
  const distance = Math.hypot(deltaX, deltaY);
  const angle = (Math.atan2(deltaY, deltaX) * 180) / Math.PI;
  return (
    <span
      className={classes.laserPath}
      data-look={laser.look}
      style={
        {
          left: laser.fromX,
          top: laser.fromY,
          width: distance,
          transform: `rotate(${angle}deg)`,
          "--laser-distance": `${distance}px`,
          "--laser-delay": `${laser.delayMs}ms`,
          "--laser-duration": `${laser.durationMs}ms`,
          "--laser-color": LASER_COLOR[laser.color],
        } as CSSProperties
      }
    >
      <span
        className={`${classes.laserBolt} ${laser.color === "cannon" ? classes.cannonBolt : ""}`}
      />
    </span>
  );
}

function isTyping(target: EventTarget | null): boolean {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable ||
      ["INPUT", "TEXTAREA", "SELECT", "BUTTON"].includes(target.tagName))
  );
}

/**
 * A replay never blocks play: Esc or Space (outside text fields and buttons) or the "Skip"
 * pill ends it at once and the map shows its final state.
 */
function useSkipShortcut(active: boolean, skip: (() => void) | undefined) {
  useEffect(() => {
    if (!active || !skip) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented || isTyping(event.target)) return;
      if (event.key !== "Escape" && event.key !== " ") return;
      event.preventDefault();
      skip();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [active, skip]);
}

export function MapUnitTransitionLayer() {
  const mapReplay = useMapReplay();
  const { transitions, lasers, flightEffects, skip } = mapReplay;
  const gameData = useGameData();
  const lawsInPlay = gameData?.lawsInPlay;
  // U1 faction docks (T-0143): the production moment on the dock that made the new units.
  const forges = useMemo(() => planDockForges(transitions, gameData), [transitions, gameData]);
  const resolveColorAlias = useResolveColorAlias();
  const hasContent =
    transitions.length > 0 ||
    lasers.length > 0 ||
    flightEffects.length > 0 ||
    mapReplay.commandTokens.length > 0 ||
    mapReplay.controlTokens.length > 0;
  useSkipShortcut(mapReplay.active && hasContent, skip);

  const replaySounds = useMemo(
    () =>
      mapReplay.active && hasContent
        ? planMapReplaySounds({
            transitions,
            lasers,
            flightEffects,
            forges,
            durationMs: mapReplay.durationMs,
          })
        : [],
    [mapReplay.active, hasContent, transitions, lasers, flightEffects, forges, mapReplay.durationMs],
  );

  useEffect(() => {
    if (replaySounds.length === 0 || prefersReducedMotion()) return;
    preloadBattleSounds();
    const timers = replaySounds.map((cue) =>
      window.setTimeout(() => playBattleSound(cue.name, cue.opts), cue.atMs),
    );
    return () => timers.forEach((t) => window.clearTimeout(t));
  }, [mapReplay.key, replaySounds]);

  if (!mapReplay.active || !hasContent) return null;

  return (
    <>
    {/* Outside the layer: gates open below the units, the layer lies above them. */}
    <WarSunGates effects={flightEffects.filter(isGateEffect)} replayKey={mapReplay.key} />
    <div className={classes.layer} aria-hidden="true">
      {skip &&
        createPortal(
          <button
            type="button"
            className={classes.skip}
            onClick={skip}
            aria-label="Skip movement animation"
          >
            Skip ⏭
          </button>,
          document.body,
        )}
      {flightEffects.map((effect, index) => (
        <MapFlightEffectMark key={`${mapReplay.key}-effect-${index}`} effect={effect} />
      ))}
      {mapReplay.commandTokens.map((token) => {
        const colorAlias = resolveColorAlias(token.faction);
        return (
          <div
            key={`${mapReplay.key}-command-${token.position}-${token.faction}-${token.index}`}
            className={TOKEN_KIND_CLASS[token.kind]}
            style={tokenTimingStyle(token)}
          >
            <CommandCounter colorAlias={colorAlias} faction={token.faction} />
          </div>
        );
      })}
      {mapReplay.controlTokens.map((token) => {
        const colorAlias = resolveColorAlias(token.faction);
        return (
          <div
            key={`${mapReplay.key}-control-${token.position}-${token.planet}-${token.faction}-${token.kind}`}
            className={TOKEN_KIND_CLASS[token.kind]}
            style={tokenTimingStyle(token)}
          >
            <ControlToken
              colorAlias={colorAlias}
              faction={token.faction}
              style={{ transform: "translate(-50%, -50%)" }}
            />
          </div>
        );
      })}
      {lasers.map((laser, index) => (
        <MapLaser key={`${mapReplay.key}-laser-${index}`} laser={laser} />
      ))}
      {forges.map((forge) => (
        <DockForge key={`${mapReplay.key}-forge-${forge.key}`} forge={forge} />
      ))}
      {transitions.map((transition, index) => {
        const { stack } = transition;
        const colorAlias = resolveColorAlias(stack.faction);

        return (
          <UnitStack
            key={`${mapReplay.key}-${transition.kind}-${stack.faction}-${stack.entityId}-${index}`}
            stack={stack}
            stackKey={`map-transition-${index}`}
            colorAlias={colorAlias}
            lawsInPlay={lawsInPlay}
            mapTransition={transition}
            dockForge={forgeLookFor(transition, forges)}
          />
        );
      })}
    </div>
    </>
  );
}
