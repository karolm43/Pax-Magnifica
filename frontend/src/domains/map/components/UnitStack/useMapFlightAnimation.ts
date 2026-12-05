import { useLayoutEffect, useRef } from "react";
import {
  buildCargoKeyframes,
  buildPathKeyframes,
  flightDuration,
  type FlightLeg,
} from "@/entities/replay/flightPath";
import type { CargoRide } from "@/entities/replay/types";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import { DRIVE_SELECTOR, SHIELD_SELECTOR, THRUST_SELECTOR } from "./FlightEngines";

type Options = {
  enabled: boolean;
  deltaX: number;
  deltaY: number;
  rotateToTrajectory: boolean;
  delayMs: number;
  holdFromMs?: number;
  hideAfterMs?: number;
  startRotationDeg?: number;
  holdRotationDeg?: number;
  parkRotationDeg?: number;
  /** Multi-hop route relative to the start (live moves); replaces the single arc. */
  path?: FlightLeg[];
  /** The ship spent Gravity Drive: its gravity field is animated along the flight. */
  gravityDrive?: boolean;
  /** Cargo packed into a carrier (relative to the start); replaces the flight. */
  cargoRide?: CargoRide;
  continuation?: {
    deltaX: number;
    deltaY: number;
    delayMs: number;
    startRotationDeg?: number;
    parkRotationDeg?: number;
    /** Routed second flight (a war sun retreating through its gate); replaces the arc. */
    path?: FlightLeg[];
  };
};

// A cubic path is visually smooth at this density while avoiding dozens
// of extra keyframe objects for large fleet movements.
const SAMPLE_COUNT = 20;
/** Shares of the flight: the turn onto the course ends / the turn to the parked heading starts. */
const DEPARTURE_END = 0.18;
const LANDING_START = 0.78;
const NATIVE_NORTHWEST_ANGLE = -135;
// Restrained launch / cruise / braking profile. The curve spends most of its
// time near full speed, but eases cleanly into both ends of the flight.
const FLIGHT_EASING = "cubic-bezier(0.42, 0.05, 0.2, 1)";

const smoothstep = (progress: number) => progress * progress * (3 - 2 * progress);

function unwrapAngle(previous: number, next: number): number {
  let unwrapped = next;
  while (unwrapped - previous > 180) unwrapped -= 360;
  while (unwrapped - previous < -180) unwrapped += 360;
  return unwrapped;
}

/**
 * The single arc of history replays without a route. Ships turn once onto the course while they
 * launch and once to their parked heading while they brake, each the shorter way round;
 * everything else (`rotateToTrajectory` false) stays upright. War suns never fly it between
 * systems (they get a gate), only to shift into their final berth.
 */
export function buildFlightKeyframes({
  startX,
  startY,
  endX,
  endY,
  rotateToTrajectory,
  startRotationDeg,
  parkRotationDeg,
}: {
  startX: number;
  startY: number;
  endX: number;
  endY: number;
  rotateToTrajectory: boolean;
  startRotationDeg: number;
  parkRotationDeg: number;
}): Keyframe[] {
  const deltaX = endX - startX;
  const deltaY = endY - startY;
  const distance = Math.hypot(deltaX, deltaY);
  const perpendicularX = distance === 0 ? 0 : -deltaY / distance;
  const perpendicularY = distance === 0 ? 0 : deltaX / distance;
  const bend = Math.min(150, Math.max(rotateToTrajectory ? 36 : 0, distance * 0.17));
  const bendDirection = deltaX > 0 || (deltaX === 0 && deltaY >= 0) ? 1 : -1;
  const launchLead = Math.min(
    54,
    Math.max(14, distance * 0.09),
    distance * 0.18,
  );
  const launchAngle =
    ((NATIVE_NORTHWEST_ANGLE + startRotationDeg) * Math.PI) / 180;
  const control1X =
    startX +
    (rotateToTrajectory
      ? Math.cos(launchAngle) * launchLead
      : deltaX * 0.22 + perpendicularX * bend * bendDirection * 0.35);
  const control1Y =
    startY +
    (rotateToTrajectory
      ? Math.sin(launchAngle) * launchLead
      : deltaY * 0.22 + perpendicularY * bend * bendDirection * 0.35);
  const control2X =
    startX + deltaX * 0.58 + perpendicularX * bend * bendDirection;
  const control2Y =
    startY + deltaY * 0.58 + perpendicularY * bend * bendDirection;

  const tangentAngle = (t: number) => {
    const inverseT = 1 - t;
    const tangentX =
      3 * inverseT * inverseT * (control1X - startX) +
      6 * inverseT * t * (control2X - control1X) +
      3 * t * t * (endX - control2X);
    const tangentY =
      3 * inverseT * inverseT * (control1Y - startY) +
      6 * inverseT * t * (control2Y - control1Y) +
      3 * t * t * (endY - control2Y);
    return (Math.atan2(tangentY, tangentX) * 180) / Math.PI - NATIVE_NORTHWEST_ANGLE;
  };
  // Each turn is fixed once: choosing the way round anew per sample could flip it mid-turn.
  const course = unwrapAngle(startRotationDeg, tangentAngle(DEPARTURE_END));
  let previousRotation = course;
  let landing: { from: number; to: number } | undefined;
  return Array.from({ length: SAMPLE_COUNT + 1 }, (_, index) => {
    const t = index / SAMPLE_COUNT;
    const inverseT = 1 - t;
    const x =
      inverseT ** 3 * startX +
      3 * inverseT * inverseT * t * control1X +
      3 * inverseT * t * t * control2X +
      t ** 3 * endX;
    const y =
      inverseT ** 3 * startY +
      3 * inverseT * inverseT * t * control1Y +
      3 * inverseT * t * t * control2Y +
      t ** 3 * endY;
    let rotation = 0;
    if (rotateToTrajectory) {
      if (t < DEPARTURE_END) {
        rotation =
          startRotationDeg + (course - startRotationDeg) * smoothstep(t / DEPARTURE_END);
      } else {
        rotation = unwrapAngle(previousRotation, tangentAngle(t));
        previousRotation = rotation;
      }
      if (t >= LANDING_START) {
        landing ??= { from: rotation, to: unwrapAngle(rotation, parkRotationDeg) };
        rotation =
          landing.from +
          (landing.to - landing.from) * smoothstep((t - LANDING_START) / (1 - LANDING_START));
      }
    }

    return {
      offset: t,
      opacity: 1,
      transform: `translate(-50%, -50%) translate(${x}px, ${y}px) rotate(${rotation}deg)`,
    };
  });
}

/**
 * Runs a cancellable, React-lifecycle-owned flight animation along a cubic
 * Bézier. Unit artwork natively points northwest, so ship rotation is offset
 * from that angle to follow the path tangent. Badge and ground-unit stacks
 * follow the same path while remaining upright.
 */
export function useMapFlightAnimation({
  enabled,
  deltaX,
  deltaY,
  rotateToTrajectory,
  delayMs,
  holdFromMs,
  hideAfterMs,
  startRotationDeg = 0,
  holdRotationDeg,
  parkRotationDeg = 0,
  path,
  gravityDrive = false,
  cargoRide,
  continuation,
}: Options) {
  // Effect dependencies by value (a new object each render must not restart the flight).
  const pathKey = path ? JSON.stringify(path) : "";
  const cargoKey = cargoRide ? JSON.stringify(cargoRide) : "";
  const continuationKey = continuation?.path ? JSON.stringify(continuation.path) : "";
  const elementRef = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const element = elementRef.current;
    if (!enabled || !element) return;
    if (prefersReducedMotion()) return;

    const legs = pathKey ? (JSON.parse(pathKey) as FlightLeg[]) : undefined;
    const ride = cargoKey ? (JSON.parse(cargoKey) as CargoRide) : undefined;
    const flight =
      !ride && legs
        ? buildPathKeyframes({
            start: { x: 0, y: 0 },
            legs,
            rotateToTrajectory,
            startRotationDeg,
            parkRotationDeg,
            gravityDrive,
          })
        : undefined;
    const routed = ride
      ? buildCargoKeyframes({
          board: { x: ride.boardX, y: ride.boardY },
          land: { x: ride.landX, y: ride.landY },
          arrival: { x: deltaX, y: deltaY },
          packMs: ride.packMs,
          rideMs: ride.rideMs,
          unpackMs: ride.unpackMs,
          lost: ride.lost,
        })
      : flight;
    const keyframes =
      routed?.keyframes ??
      buildFlightKeyframes({
        startX: 0,
        startY: 0,
        endX: deltaX,
        endY: deltaY,
        rotateToTrajectory,
        startRotationDeg,
        parkRotationDeg,
      });

    const holdAnimation =
      holdFromMs !== undefined
        ? element.animate(
            [
              { opacity: 0 },
              {
                opacity: 1,
                transform: `translate(-50%, -50%) rotate(${holdRotationDeg ?? startRotationDeg}deg)`,
              },
            ],
            {
              duration: 1,
              delay: holdFromMs,
              fill: "forwards",
            },
          )
        : undefined;
    // A routed path bakes its pace (cruise, rift slingshot, nebula drag) into the keyframe
    // offsets, so it runs on linear timing. It also holds its first frame during the delay
    // ("both"): ships waiting for cargo to board stay visible at rest instead of vanishing.
    // A unit with `holdFromMs` (a war sun's retreat) must not show before that moment.
    const animation = element.animate(keyframes, {
      duration: routed?.durationMs ?? flightDuration(deltaX, deltaY),
      delay: delayMs,
      easing: routed ? "linear" : FLIGHT_EASING,
      fill: routed && holdFromMs === undefined ? "both" : "forwards",
    });
    // Engine flames and wake follow the ship's thrust (rendered as children, so present now).
    const thrustAnimations = flight
      ? Array.from(element.querySelectorAll<HTMLElement>(THRUST_SELECTOR), (node) =>
          node.animate(flight.thrust, {
            duration: flight.durationMs,
            delay: delayMs,
            easing: "linear",
            fill: "both",
          }),
        )
      : [];
    // Force fields on the hull: Antimass Deflectors in asteroid fields, the Gravity Drive well.
    const fieldAnimations = flight
      ? [
          [SHIELD_SELECTOR, flight.shield],
          [DRIVE_SELECTOR, flight.drive],
        ].flatMap(([selector, frames]) =>
          Array.from(element.querySelectorAll<HTMLElement>(selector as string), (node) =>
            node.animate(frames as Keyframe[], {
              duration: flight.durationMs,
              delay: delayMs,
              easing: "linear",
              fill: "both",
            }),
          ),
        )
      : [];
    const continuationTurns = {
      rotateToTrajectory,
      startRotationDeg: continuation?.startRotationDeg ?? parkRotationDeg,
      parkRotationDeg: continuation?.parkRotationDeg ?? 0,
    };
    const routedContinuation = continuationKey
      ? buildPathKeyframes({
          start: { x: deltaX, y: deltaY },
          legs: JSON.parse(continuationKey) as FlightLeg[],
          ...continuationTurns,
        })
      : undefined;
    const continuationKeyframes =
      routedContinuation?.keyframes ??
      (continuation
        ? buildFlightKeyframes({
            startX: deltaX,
            startY: deltaY,
            endX: continuation.deltaX,
            endY: continuation.deltaY,
            ...continuationTurns,
          })
        : undefined);
    const continuationAnimation =
      continuation && continuationKeyframes
        ? element.animate(continuationKeyframes, {
            duration:
              routedContinuation?.durationMs ??
              flightDuration(
                continuation.deltaX - deltaX,
                continuation.deltaY - deltaY,
              ),
            delay: continuation.delayMs,
            easing: routedContinuation ? "linear" : FLIGHT_EASING,
            fill: "forwards",
          })
        : undefined;
    let disposed = false;
    const commitFinishedFlight = (
      finishedAnimation: Animation,
      finishedKeyframes: Keyframe[],
    ) => {
      void finishedAnimation.finished.then(
        () => {
          if (disposed) return;
          element.style.opacity = "1";
          element.style.transform = String(finishedKeyframes.at(-1)?.transform);
          element.style.willChange = "auto";
          element.style.filter = "none";
          finishedAnimation.cancel();
          holdAnimation?.cancel();
        },
        () => {},
      );
    };
    commitFinishedFlight(animation, keyframes);
    if (continuationAnimation && continuationKeyframes)
      commitFinishedFlight(continuationAnimation, continuationKeyframes);
    const hideTimer =
      hideAfterMs === undefined
        ? undefined
        : window.setTimeout(() => {
            element.style.visibility = "hidden";
          }, hideAfterMs);
    return () => {
      disposed = true;
      animation.cancel();
      for (const thrust of thrustAnimations) thrust.cancel();
      for (const field of fieldAnimations) field.cancel();
      continuationAnimation?.cancel();
      holdAnimation?.cancel();
      if (hideTimer !== undefined) window.clearTimeout(hideTimer);
      element.style.opacity = "";
      element.style.transform = "";
      element.style.willChange = "";
      element.style.filter = "";
      element.style.visibility = "";
    };
  }, [
    enabled,
    deltaX,
    deltaY,
    rotateToTrajectory,
    delayMs,
    holdFromMs,
    hideAfterMs,
    startRotationDeg,
    holdRotationDeg,
    parkRotationDeg,
    pathKey,
    gravityDrive,
    cargoKey,
    continuation?.deltaX,
    continuation?.deltaY,
    continuation?.delayMs,
    continuation?.startRotationDeg,
    continuation?.parkRotationDeg,
    continuationKey,
  ]);

  return elementRef;
}
