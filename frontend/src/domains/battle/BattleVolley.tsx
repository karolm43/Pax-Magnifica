import {
  useLayoutEffect,
  useState,
  type CSSProperties,
  type RefObject,
} from "react";
import { type Bolt, type Volley } from "./useBattleFx";
import { BattleSmoke, type SmokeTrail } from "./BattleSmoke";
import type { FlightDirector } from "./flightDirector";
import type { PlannedShot } from "./manoeuvres";
import { measureField } from "./volleyField";
import { SignatureShot, type Weapon } from "./SignatureShot";

import { playBattleSound, type SoundName } from "./battleSound";
import styles from "./BattleOverlay.module.css";
import tyrantFx from "./TyrantLament.module.css";

/* Okręty z ciężkim uzbrojeniem (war sun, flagowiec, dreadnought): grubsze wiązki i dźwięk.
   PAX relic Tyrant's Lament (T-0179): its hits land as heavy ones (flinch, impact sound). */
const HEAVY_BASES = new Set(["ws", "fs", "dn", "tyrantslament"]);

/** The PAX relic whose every die is the `tyrant` round (T-0177/T-0179). */
const TYRANT = "tyrantslament";

type ShotKind =
  | "laser"
  | "plasma"
  | "flak"
  | "sun"
  | "tracer"
  | "shell"
  | "missile"
  /** PAX relic Tyrant's Lament (T-0179): a dark slug in a rippled broadside (`TyrantLament.module.css`). */
  | "tyrant";

/** Lot rakiety (ms) — wolniejsza od wiązek, łukiem, ze smugą dymu (`missileFly` w CSS). */
const MISSILE_MS = 1300;
/* Okręty odpalające RAKIETY: krążowniki i lotniskowce zawsze, dreadnought co drugą kością. */
const MISSILE_BASES = new Set(["ca", "cv"]);

/** Czas lotu pocisku (ms): kule smugowe i flak są szybkie, reszta wolniejsza. */
const travelOf = (s: {
  afb: boolean;
  heavy?: boolean;
  ground?: "tracer" | "shell";
  missile?: boolean;
  strafe?: boolean;
}) =>
  s.ground === "shell"
    ? s.heavy
      ? 1900
      : 1500
    : s.ground === "tracer"
      ? TRACER_MS
      : s.afb
      ? 550
      : s.strafe
        ? STRAFE_MS
      : s.missile
        ? MISSILE_MS
        : TRAVEL_MS;

/** Guns of a fighter in a dive: short and fast (`data-strafe` in the CSS). */
const STRAFE_MS = 380;
/** Lot kuli smugowej piechoty (ms) — zgodny z `.beam[data-kind="tracer"]` w CSS. */
const TRACER_MS = 400;
/** Seria piechoty: tyle kul na jedną kość, co tyle ms. */
const BURST = 3;
const BURST_GAP_MS = 85;

/**
 * Broń jednostki w walce naziemnej: piechota strzela seriami z karabinu (kule smugowe),
 * mech i pozostałe (np. struktury) — z działa, pociskiem łukiem.
 */
export function groundWeapon(base: string): "tracer" | "shell" {
  return base === "gf" ? "tracer" : "shell";
}

/**
 * Odrzut strzelającej jednostki naziemnej (Web Animations, bez stanu Reacta): mech cofa się
 * ciężko po wystrzale z działa, piechota drga przy serii. `away` = kierunek od wroga (±1).
 */
function recoil(el: Element, kind: "tracer" | "shell", away: number, delayMs: number) {
  const sprite = el.querySelector(`.${styles.shipSprite}`);
  if (!sprite || typeof sprite.animate !== "function") return;
  const frames =
    kind === "shell"
      ? [
          { transform: "none" },
          { transform: `translate(${away * 8}px, -2px)`, offset: 0.12 },
          { transform: `translate(${away * 3}px, 0)`, offset: 0.5 },
          { transform: "none" },
        ]
      : [
          { transform: "none" },
          { transform: `translateX(${away * 2}px)`, offset: 0.15 },
          { transform: "none", offset: 0.35 },
          { transform: `translateX(${away * 2}px)`, offset: 0.5 },
          { transform: "none", offset: 0.7 },
          { transform: `translateX(${away * 2}px)`, offset: 0.85 },
          { transform: "none" },
        ];
  sprite.animate(frames, {
    duration: kind === "shell" ? 520 : BURST * BURST_GAP_MS + 60,
    delay: Math.max(0, delayMs),
    easing: "ease-out",
  });
}

/**
 * Maps a screen-space jolt into the frame of a rotated `.shipSprite` (its CSS `transform` is a
 * rotation, possibly mirrored): a child's `translate` is applied inside that rotation, so the
 * vector goes through the inverse (= transposed) matrix. No transform -> unchanged.
 */
export function joltInFrame(transform: string, dx: number, dy: number): [number, number] {
  const m = /^matrix\(([^)]+)\)$/.exec(transform.trim());
  if (!m) return [dx, dy];
  const [a, b, c, d] = m[1].split(",").map(Number);
  const len = Math.hypot(a, b) || 1;
  const r = (v: number) => Math.round((v / len) * 10) / 10 || 0;
  return [r(a * dx + b * dy), r(c * dx + d * dy)];
}

/**
 * Which layer of a hit ship flinches. An ordinary ship jolts and flashes as a whole
 * (`.shipSprite`). A PAX relic unit (T-0193) flinches on its hull only: the relic aura and owner
 * ring sit inside the same `<Unit>` and keep their look and place, so the target is the hull
 * sprite, `base` is the hull's own static filter (the obsidian look of `RelicLook.module.css`,
 * kept under the flash so the hull never jumps back to the raw art) and `frame` the rotation of
 * the `.shipSprite` around it (the jolt is mapped into it, see `joltInFrame`).
 */
export function flinchTarget(el: Element): { target: Element | null; base: string; frame: string } {
  const sprite = el.querySelector(`.${styles.shipSprite}`);
  const hull = relicOf(el) ? sprite?.querySelector(".unit-sprite") : null;
  if (!sprite || !hull) return { target: sprite, base: "", frame: "none" };
  const own = getComputedStyle(hull).filter;
  return {
    target: hull,
    base: own && own !== "none" ? `${own} ` : "",
    frame: getComputedStyle(sprite).transform || "none",
  };
}

/**
 * Reakcja trafionej jednostki: biały błysk kadłuba i szarpnięcie od strony strzału (Web
 * Animations na właściwościach `translate`/`filter` — nie psują obrotu sprite'a z CSS).
 * `away` = kierunek od strzelca (±1); ciężkie trafienie szarpie mocniej. Same curve and duration
 * for every ship; only the layer differs for a relic unit (`flinchTarget`).
 */
function flinch(el: Element, away: number, delayMs: number, heavy: boolean) {
  const { target, base, frame } = flinchTarget(el);
  if (!target || typeof target.animate !== "function") return;
  const k = heavy ? 2 : 1;
  const at = (dx: number, dy: number) => {
    const [x, y] = joltInFrame(frame, dx, dy);
    return `${x}px ${y}px`;
  };
  target.animate(
    [
      { translate: "0 0", filter: `${base}brightness(1)` },
      { translate: at(away * 5 * k, -1 * k), filter: `${base}brightness(2.6)`, offset: 0.12 },
      { translate: at(away * -2 * k, 0), filter: `${base}brightness(1.4)`, offset: 0.35 },
      { translate: at(away * k, 0), offset: 0.6 },
      { translate: "0 0", filter: `${base}brightness(1)` },
    ],
    { duration: heavy ? 520 : 380, delay: Math.max(0, delayMs), easing: "ease-out" },
  );
}

/**
 * Super Dreadnought level of a shooter (`data-sdn` from `BattleFleet`, rule U1 pilot T-0137):
 * "1"/"2", or undefined for every other ship.
 */
export function sdnOf(el: Element | null | undefined): string | undefined {
  return el?.getAttribute("data-sdn") ?? undefined;
}

/**
 * Relic unit id of a shooter (`data-relic` from `BattleFleet`, T-0177), or undefined for every
 * other ship. Its only user today is the Tyrant's Lament shot kind.
 */
export function relicOf(el: Element | null | undefined): string | undefined {
  return el?.getAttribute("data-relic") ?? undefined;
}

/**
 * Super Dreadnought II "Mindnet relay" (T-0138, rule U1 widened: shots from unexpected points).
 * Lore: the sdn2 flavour text's "red optical arrays" (`entities/lore/cardLore.ts`). Every second
 * bolt of a II leaves NOT from the hull but from a red optical array that opens in space beside it
 * (alternating flanks, a little behind the ship). Version I and every other ship fire from the hull.
 * Returns the origin and whether it is a relay point.
 */
export function relayOrigin(
  from: { x: number; y: number },
  to: { x: number; y: number },
  shipSize: number,
  shot: number,
  sdn: string | undefined,
): { x: number; y: number; relay: boolean } {
  if (sdn !== "2" || shot % 2 === 0) return { ...from, relay: false };
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const len = Math.hypot(dx, dy) || 1;
  const flank = shot % 4 === 1 ? 1 : -1;
  const off = shipSize * 0.85;
  const back = shipSize * 0.35;
  return {
    x: from.x + (-dy / len) * off * flank - (dx / len) * back,
    y: from.y + (dx / len) * off * flank - (dy / len) * back,
    relay: true,
  };
}

/** U1 infantry look of a shooter (`data-inf` from `BattleFleet`, T-0141): "letani:2" etc. */
export function infOf(el: Element | null | undefined): string | undefined {
  return el?.getAttribute("data-inf") ?? undefined;
}

/**
 * U1 infantry II shots from off-hull points (T-0141, the `relayOrigin` grammar). Every second
 * round of a version II leaves from somewhere else than the trooper:
 * - Letani Warrior II: from a sprout BEHIND the warrior, low on the ground (lw2 flavour text,
 *   `entities/lore/cardLore.ts`: pollen "taking root in the shell craters behind the advance").
 * - Spec Ops II: from a flanking operative BESIDE the squad (so2 flavour text: "drop-troopers ...
 *   cutting through the perimeter wire"; alternating flanks).
 * Every other shooter (and version I) fires from its own position.
 */
export function infantryOrigin(
  from: { x: number; y: number },
  to: { x: number; y: number },
  size: number,
  shot: number,
  inf: string | undefined,
): { x: number; y: number; relay: boolean } {
  const sprout = inf === "letani:2";
  if ((!sprout && inf !== "specops:2") || shot % 2 === 0) return { ...from, relay: false };
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const len = Math.hypot(dx, dy) || 1;
  const flank = shot % 4 === 1 ? 1 : -1;
  const off = size * (sprout ? 0.3 : 0.95);
  const back = size * (sprout ? 0.95 : 0.1);
  return {
    x: from.x + (-dy / len) * off * flank - (dx / len) * back,
    // A sprout grows from the ground: a little lower than the warrior's gun.
    y: from.y + (dx / len) * off * flank - (dy / len) * back + (sprout ? size * 0.25 : 0),
    relay: true,
  };
}

/** U1 destroyer look of a shooter (`data-dd` from `BattleFleet`, T-0142): "swa:2" etc. */
export function ddOf(el: Element | null | undefined): string | undefined {
  return el?.getAttribute("data-dd") ?? undefined;
}

/**
 * U1 destroyer II shots from off-hull points (T-0142, the `relayOrigin` grammar). Every second
 * shot of a version II leaves from somewhere else than the hull (lore: `entities/lore/cardLore.ts`):
 * - Strike Wing Alpha II: a WINGMAN diving in ahead and beside the ship (swa2: "Gull-winged
 *   interceptors dove in tight formation through the flak bursts"; alternating flanks).
 * - Exile II: a breach that opens far out, two thirds of the way to the TARGET and off to one
 *   side (crimson_destroyer: "drops out of a crimson breach, rakes the convoy's escorts").
 * - Linkship II: from BEHIND the line, where the consortium's batteries sit (linkship2:
 *   "feeding unified firing solutions ... straight to the consortium's heavy batteries").
 * Version I and every other ship fire from the hull.
 */
export function destroyerOrigin(
  from: { x: number; y: number },
  to: { x: number; y: number },
  size: number,
  shot: number,
  dd: string | undefined,
): { x: number; y: number; relay: boolean } {
  if (!dd?.endsWith(":2") || shot % 2 === 0) return { ...from, relay: false };
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const len = Math.hypot(dx, dy) || 1;
  const ux = dx / len;
  const uy = dy / len;
  const flank = shot % 4 === 1 ? 1 : -1;
  // [sideways, forward] in multiples of the ship size (Exile: forward in path fractions).
  const [side, ahead] = dd.startsWith("swa")
    ? [size * 0.8, size * 0.45]
    : dd.startsWith("exile")
      ? [size * 0.9, len * 0.62]
      : [size * 0.35, -size * 1.5];
  return {
    x: from.x + -uy * side * flank + ux * ahead,
    y: from.y + ux * side * flank + uy * ahead,
    relay: true,
  };
}

/** U1 cruiser look of a shooter (`data-ca` from `BattleFleet`, T-0144): "se:1", "se:2", "corsair". */
export function caOf(el: Element | null | undefined): string | undefined {
  return el?.getAttribute("data-ca") ?? undefined;
}

/** U1 Hel-Titan look of a shooter (`data-pd` from `BattleFleet`, T-0144): "ht:1" / "ht:2". */
export function pdOf(el: Element | null | undefined): string | undefined {
  return el?.getAttribute("data-pd") ?? undefined;
}

/**
 * U1 cruiser shots from off-hull points (T-0144, the `relayOrigin` grammar; lore in
 * `entities/lore/cardLore.ts`). Every second shot leaves from somewhere else than the hull:
 * - Saturn Engine II: from a point straight AHEAD, on the line to the target - the ship has closed
 *   in (se2: "its reinforced spine built to take a dreadnought's broadside and keep closing").
 * - Corsair: from the target's BLIND SPOT, behind it and off to one side, so the shot comes back at
 *   it from its own rear (mentak_cruiser3: "cutting through the blockade's blind spot ... We didn't
 *   come to trade broadsides"). The Corsair has one version only.
 * Saturn Engine I and every other ship fire from the hull.
 */
export function cruiserOrigin(
  from: { x: number; y: number },
  to: { x: number; y: number },
  size: number,
  shot: number,
  ca: string | undefined,
): { x: number; y: number; relay: boolean } {
  if ((ca !== "se:2" && ca !== "corsair") || shot % 2 === 0) return { ...from, relay: false };
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const len = Math.hypot(dx, dy) || 1;
  const ux = dx / len;
  const uy = dy / len;
  if (ca === "se:2") {
    const ahead = Math.min(size * 1.25, len * 0.45);
    return { x: from.x + ux * ahead, y: from.y + uy * ahead, relay: true };
  }
  const flank = shot % 4 === 1 ? 1 : -1;
  return {
    x: to.x + ux * size * 1.3 - uy * size * 0.9 * flank,
    y: to.y + uy * size * 1.3 + ux * size * 0.9 * flank,
    relay: true,
  };
}

/**
 * U1 Hel-Titan II shots from off-hull points (T-0144): every second round leaves from a plasma
 * barrel RAISED above the monolith, on alternating shoulders (ht2: "Plasma barrels rose from the
 * collarbone plates"). Version I fires from its own position.
 */
export function titanOrigin(
  from: { x: number; y: number },
  size: number,
  shot: number,
  pd: string | undefined,
): { x: number; y: number; relay: boolean } {
  if (pd !== "ht:2" || shot % 2 === 0) return { ...from, relay: false };
  const flank = shot % 4 === 1 ? 1 : -1;
  return { x: from.x + flank * size * 0.32, y: from.y - size * 0.95, relay: true };
}

/** U1 Exotrireme level of a shooter (`data-exo` from `BattleFleet`, T-0145): "1" / "2". */
export function exoOf(el: Element | null | undefined): string | undefined {
  return el?.getAttribute("data-exo") ?? undefined;
}

/** Prototype War Sun level of a shooter (`data-proto` from `BattleFleet`): "1" / "2". */
export function protoOf(el: Element | null | undefined): string | undefined {
  return el?.getAttribute("data-proto") ?? undefined;
}

/** How far the Exotrireme II hull lunges forward on a ram shot (fraction of its size). */
export const EXO_RAM = 0.55;

/**
 * U1 Exotrireme II ram (T-0145; exo2 flavour text, `entities/lore/cardLore.ts`: "locked the main
 * thrusters to full burn and set a collision vector straight into the opposing dreadnought's
 * superstructure"). Every second slug of a II is fired at the end of a RAM: the hull itself lunges
 * at the target (`ram`), and the slug leaves from where its bow is at that moment, ahead of the
 * resting hull. Version I and every other ship fire from the hull.
 */
export function exoOrigin(
  from: { x: number; y: number },
  to: { x: number; y: number },
  size: number,
  shot: number,
  exo: string | undefined,
): { x: number; y: number; relay: boolean } {
  if (exo !== "2" || shot % 2 === 0) return { ...from, relay: false };
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const len = Math.hypot(dx, dy) || 1;
  const reach = Math.min(size * EXO_RAM, len * 0.4);
  return { x: from.x + (dx / len) * reach, y: from.y + (dy / len) * reach, relay: true };
}

/**
 * Prototype War Sun II slag rain (T-0145; pws2 flavour text: "Slag rained from the orbital rings of
 * Muaat"). Every second shot of a II does not leave the sun: molten slag falls onto the target from
 * high ABOVE it (alternating a little left and right). Version I fires from the sun.
 */
export function protoOrigin(
  from: { x: number; y: number },
  to: { x: number; y: number },
  size: number,
  shot: number,
  proto: string | undefined,
): { x: number; y: number; relay: boolean } {
  if (proto !== "2" || shot % 2 === 0) return { ...from, relay: false };
  const flank = shot % 4 === 1 ? 1 : -1;
  return { x: to.x + flank * size * 0.3, y: Math.max(10, to.y - size * 2.3), relay: true };
}

/**
 * The Exotrireme II hull lunges at its target and falls back (Web Animations on the `.hull`
 * `translate`, added to its idle drift): it reaches the ram point as the slug leaves at `delayMs`.
 */
function ram(el: Element, ux: number, uy: number, reach: number, delayMs: number) {
  // The whole hull lunges - sprite, engines and aura together - on top of its idle drift (`add`).
  const sprite = el.querySelector(`.${styles.hull}`);
  if (!sprite || typeof sprite.animate !== "function") return;
  // One lunge at a time per hull: a second ram that starts while the first is still out would
  // replace it mid-way (and snap the hull back); that shot still leaves from the ram point.
  const start = performance.now() + delayMs - RAM_LEAD_MS;
  if ((RAM_UNTIL.get(sprite) ?? -Infinity) > start) return;
  RAM_UNTIL.set(sprite, start + RAM_MS);
  const x = (ux * reach).toFixed(1);
  const y = (uy * reach).toFixed(1);
  sprite.animate(
    [
      { translate: "0 0" },
      // Brace (draw back a little), then a hard, accelerating lunge that peaks as the slug leaves.
      { translate: `${(-ux * reach * 0.12).toFixed(1)}px ${(-uy * reach * 0.12).toFixed(1)}px`, offset: 0.2, easing: "ease-in" },
      { translate: `${x}px ${y}px`, offset: 0.42 },
      { translate: `${x}px ${y}px`, offset: 0.55, easing: "ease-in-out" },
      { translate: "0 0" },
    ],
    // A negative delay starts the lunge part-way, so it still peaks as the slug leaves.
    { duration: RAM_MS, delay: delayMs - RAM_LEAD_MS, easing: "linear", composite: "add" },
  );
}

/** Ram lunge length and how long before the shot it starts (it peaks at 42 %, as the slug leaves). */
const RAM_MS = 820;
const RAM_LEAD_MS = RAM_MS * 0.42;
/** When each hull's current lunge ends (`performance.now()` ms). */
const RAM_UNTIL = new WeakMap<Element, number>();

/** U1 Advanced Carrier level of a shooter (`data-cv` from `BattleFleet`, T-0146): "1" / "2". */
export function cvOf(el: Element | null | undefined): string | undefined {
  return el?.getAttribute("data-cv") ?? undefined;
}

/** U1 Hybrid Crystal Fighter level of a shooter (`data-hcf` from `BattleFleet`, T-0146): "1" / "2". */
export function hcfOf(el: Element | null | undefined): string | undefined {
  return el?.getAttribute("data-hcf") ?? undefined;
}

/**
 * U1 Advanced Carrier II drop pod (T-0146; ac2 flavour text, `entities/lore/cardLore.ts`: "patting
 * the reinforced drop-bay hatch ... she'll punch them straight through planetary flak"). Every second
 * shot of a II is a drop pod released from the drop-bay: it leaves from BELOW the hull (straight down
 * on screen, a little ahead), not from the hull's edge. Version I and every other ship fire from the hull.
 */
export function carrierOrigin(
  from: { x: number; y: number },
  to: { x: number; y: number },
  size: number,
  shot: number,
  cv: string | undefined,
): { x: number; y: number; relay: boolean } {
  if (cv !== "2" || shot % 2 === 0) return { ...from, relay: false };
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const len = Math.hypot(dx, dy) || 1;
  return { x: from.x + (dx / len) * size * 0.3, y: from.y + size * 0.85, relay: true };
}

/**
 * U1 Hybrid Crystal Fighter II hard turn (T-0146; hcf2 flavour text: crystal hulls "allowing turns
 * that would shear a metal airframe in two"). Every second shot of a II leaves from the fighter's
 * FLANK, across the line to the target (alternating flanks): the fighter has snapped into a turn a
 * metal airframe could not make, and the crystal arc of the muzzle traces that turn on the fighter.
 * Version I and every other ship fire from the hull.
 *
 * T-0169: the origin used to sit beside the TARGET, so the sliver left from the far half of the
 * window, nowhere near the fighter. It is anchored on the shooter now; `onHull` keeps it on the hull.
 */
export function fighterOrigin(
  from: { x: number; y: number },
  to: { x: number; y: number },
  size: number,
  shot: number,
  hcf: string | undefined,
): { x: number; y: number; relay: boolean } {
  if (hcf !== "2" || shot % 2 === 0) return { ...from, relay: false };
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const len = Math.hypot(dx, dy) || 1;
  const flank = shot % 4 === 1 ? 1 : -1;
  const side = size * 0.5;
  return {
    x: from.x + (-dy / len) * side * flank,
    y: from.y + (dx / len) * side * flank,
    relay: true,
  };
}

/**
 * Share of the shooter's box that an off-hull origin may reach from its centre (T-0169). The box of
 * a `[data-ship-side]` element is the square slot of the sprite; the hull drawn in it is about as
 * wide but much flatter (a cruiser slot is 75 x 73 px, its hull 75 x 36 px), so the reach is an
 * ellipse: 0.45 of the width across, 0.3 of the height up and down.
 */
export const HULL_REACH = { x: 0.45, y: 0.3 } as const;

/**
 * Pulls a shot origin back onto the shooter's own hull (T-0169, geometry audit T-0167): a point
 * outside the hull ellipse around `centre` (`HULL_REACH` of the `w` x `h` box) moves along its own
 * direction to the ellipse's rim, a point inside is kept. The relay looks keep their direction
 * (flank, stern, belly, bow); they no longer open in empty space beside the ship. Unknown size
 * (`w` or `h` is 0, e.g. no layout) keeps the point.
 */
export function onHull(
  centre: { x: number; y: number },
  point: { x: number; y: number },
  w: number,
  h: number,
): { x: number; y: number } {
  if (!(w > 0) || !(h > 0)) return point;
  const dx = point.x - centre.x;
  const dy = point.y - centre.y;
  const k = Math.hypot(dx / (w * HULL_REACH.x), dy / (h * HULL_REACH.y));
  if (k <= 1) return point;
  return { x: centre.x + dx / k, y: centre.y + dy / k };
}

/** `from` moved `reach` px away from `to` (the shooter's centre behind its muzzle). */
function backFrom(
  from: { x: number; y: number },
  to: { x: number; y: number },
  reach: number,
): { x: number; y: number } {
  const len = Math.hypot(to.x - from.x, to.y - from.y) || 1;
  return { x: from.x - ((to.x - from.x) / len) * reach, y: from.y - ((to.y - from.y) / len) * reach };
}

/**
 * Looks whose off-hull point is deliberately NOT on the shooter, so `onHull` leaves it alone: the
 * Exotrireme II ram (the hull itself lunges to the point), the Exile II breach, the Corsair's blind
 * spot behind the target and the Prototype War Sun II slag rain above the target.
 */
function farRelay(el: { dd?: string; ca?: string; exo?: string; proto?: string }): boolean {
  return Boolean(el.exo || el.proto || el.ca === "corsair" || el.dd?.startsWith("exile"));
}

/** The look attributes of a shooter that pick its shot origin. */
export type OriginLook = {
  sdn?: string;
  inf?: string;
  dd?: string;
  ca?: string;
  pd?: string;
  exo?: string;
  proto?: string;
  cv?: string;
  hcf?: string;
};

/**
 * Origin of a shot for every U1 look (version I and plain units: the hull edge `from`). An off-hull
 * (relay) point of a look that fires from its own ship is pulled onto the shooter's hull with
 * `onHull` (T-0169) - every shot starts on the unit that fires it; only the `farRelay` looks keep a
 * point away from the shooter on purpose.
 */
export function originOf(
  from: { x: number; y: number },
  to: { x: number; y: number },
  size: number,
  shot: number,
  el: OriginLook,
  /** The shooter's centre and box (`Placed`), for `onHull`. */
  hull?: { x: number; y: number; w: number; h: number },
): { x: number; y: number; relay: boolean } {
  const raw = lookOrigin(from, to, size, shot, el);
  if (!raw.relay || !hull || farRelay(el)) return raw;
  return { ...onHull(hull, raw, hull.w, hull.h), relay: true };
}

/** Gap between the rounds of one Tyrant's Lament broadside (ms). */
export const TYRANT_RIPPLE_MS = 120;
/** How far apart its gun points sit across the line of fire (share of the shooter's box height). */
export const TYRANT_GUN_SPREAD = 0.24;

/** How long the Tyrant's muzzle slit opens before its round leaves (ms). */
export const TYRANT_SLIT_LEAD_MS = 120;

/** A space round of the Tyrant's Lament (`shotKind` "tyrant"): drawn by `TyrantLament.module.css`. */
function isTyrantShot(s: { relic?: string; ground?: string; orbital?: boolean }): boolean {
  return s.relic === TYRANT && !s.ground && !s.orbital;
}

/** The fields of a shot that `tyrantBroadside` reads and rewrites. */
type BroadsideShot = {
  relic?: string;
  ground?: string;
  target: "left" | "right";
  delayMs: number;
  x1: number;
  y1: number;
  tx: number;
  ty: number;
  len: number;
  angle: number;
  /** The shooter's centre and box when it fires (for `onHull`). */
  gun?: { x: number; y: number; w: number; h: number };
};

/**
 * Tyrant's Lament broadside (T-0179; user 2026-12-07: "shots a bit more epic"; card: Combat 5 (x3),
 * flavour "Wherever it appears, death rains"). Its dice leave in threes as ONE rippled broadside:
 * the rounds of each group of three (in firing order, per firing side) leave together,
 * `TYRANT_RIPPLE_MS` apart, from three gun points spread across the line of fire and kept on its
 * hull (`onHull`, T-0169). Every other shot is returned unchanged; so is the list without a Tyrant.
 */
export function tyrantBroadside<T extends BroadsideShot>(list: T[]): T[] {
  const bySide = new Map<string, T[]>();
  for (const s of list) {
    if (s.relic !== TYRANT || s.ground) continue;
    bySide.set(s.target, [...(bySide.get(s.target) ?? []), s]);
  }
  if (bySide.size === 0) return list;
  const moved = new Map<T, T>();
  for (const shots of bySide.values()) {
    const ordered = [...shots].sort((a, b) => a.delayMs - b.delayMs);
    for (let i = 0; i < ordered.length; i += 3) {
      const group = ordered.slice(i, i + 3);
      const start = group[0].delayMs;
      group.forEach((s, k) => {
        const off = k - (group.length - 1) / 2;
        const dx = s.tx - s.x1;
        const dy = s.ty - s.y1;
        const d = Math.hypot(dx, dy) || 1;
        const spread = (s.gun?.h ?? 0) * TYRANT_GUN_SPREAD * off;
        const raw = { x: s.x1 + (-dy / d) * spread, y: s.y1 + (dx / d) * spread };
        const p = s.gun ? onHull(s.gun, raw, s.gun.w, s.gun.h) : raw;
        const ndx = s.tx - p.x;
        const ndy = s.ty - p.y;
        moved.set(s, {
          ...s,
          x1: p.x,
          y1: p.y,
          len: Math.hypot(ndx, ndy),
          angle: (Math.atan2(ndy, ndx) * 180) / Math.PI,
          delayMs: start + k * TYRANT_RIPPLE_MS,
        });
      });
    }
  }
  return list.map((s) => moved.get(s) ?? s);
}

/** The look's own origin, before `onHull`. */
function lookOrigin(
  from: { x: number; y: number },
  to: { x: number; y: number },
  size: number,
  shot: number,
  el: OriginLook,
): { x: number; y: number; relay: boolean } {
  if (el.inf) return infantryOrigin(from, to, size, shot, el.inf);
  if (el.dd) return destroyerOrigin(from, to, size, shot, el.dd);
  if (el.ca) return cruiserOrigin(from, to, size, shot, el.ca);
  if (el.pd) return titanOrigin(from, size, shot, el.pd);
  if (el.exo) return exoOrigin(from, to, size, shot, el.exo);
  if (el.proto) return protoOrigin(from, to, size, shot, el.proto);
  if (el.cv) return carrierOrigin(from, to, size, shot, el.cv);
  if (el.hcf) return fighterOrigin(from, to, size, shot, el.hcf);
  return relayOrigin(from, to, size, shot, el.sdn);
}

/** Plasma blobs in one Prototype War Sun prominence (I / II) and the gap between them (ms). */
export const PROMINENCE = { "1": { blobs: 7, gapMs: 30 }, "2": { blobs: 11, gapMs: 20 } } as const;

/**
 * Path of a Prototype War Sun shot (T-0145): a solar PROMINENCE that loops high out of the sun and
 * pours onto the target (muaat_warsun: "boils an ocean dry the moment its main aperture opens"), or,
 * for a II slag-rain shot, a short fall straight down onto it. CSS `offset-path` value.
 */
export function prominencePath(s: { x1: number; y1: number; tx: number; ty: number; relay?: boolean }, n: number): string {
  const dx = s.tx - s.x1;
  const dy = s.ty - s.y1;
  const len = Math.hypot(dx, dy) || 1;
  const bow = (s.relay ? 0.08 : 0.42) * len * (n % 2 === 0 ? 1 : -1);
  const cx = (s.x1 + s.tx) / 2 + (-dy / len) * bow;
  const cy = (s.y1 + s.ty) / 2 + (dx / len) * bow;
  return `path('M ${s.x1.toFixed(1)} ${s.y1.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${s.tx.toFixed(1)} ${s.ty.toFixed(1)}')`;
}

/**
 * Crimson Legionnaire shot sound (T-0141 feedback): muffled, not muted - "advance through artillery
 * smoke in eerie silence" (mahact_infantry flavour text). Much quieter and slowed down (lower, duller);
 * II a touch louder than I. Null for every other shooter. The pan is set by the caller.
 */
export function legionMuffle(inf: string | undefined): { gain: number; rate: number } | null {
  if (inf === "legion:1") return { gain: 0.12, rate: 0.62 };
  if (inf === "legion:2") return { gain: 0.18, rate: 0.55 };
  return null;
}

/**
 * U1 shot sounds (T-0159). The Hybrid Crystal Fighter (I and II) fires a crystal sliver, so it gets
 * a light, glassy `laser` - quieter than a capital ship on purpose (tone rule, docs/ANIMATIONS.md).
 * The Advanced Carrier II drop pod is a pod falling, not the generic plasma bolt; it uses the same
 * `dropPod` sample at the same gain as `BattleFleet` (0.4). Everything else keeps the kind -> sound
 * mapping. The pan is set by the caller.
 */
export function unitShotSound(s: {
  cv?: string;
  hcf?: string;
  relay?: boolean;
  /** PAX relic id of the shooter (`data-relic`). */
  relic?: string;
}): { name: SoundName; gain: number; rate?: number } | null {
  // Tyrant's Lament (T-0179): a slowed, deep plasma report - three of them in a ripple read as one
  // heavy broadside; no fanfare of its own (the relic "has never responded to a hail").
  if (s.relic === TYRANT) return { name: "plasma", gain: 0.85, rate: 0.7 };
  if (s.hcf) return { name: "laser", gain: 0.45, rate: 1.3 };
  if (s.cv === "2" && s.relay) return { name: "dropPod", gain: 0.4 };
  return null;
}

/** Rodzaj broni pocisku: AFB = flak; rakiety z krążowników; reszta laser (co 3.) i plazma. */
export function shotKind(
  s: {
    afb: boolean;
    sun: boolean;
    ground?: "tracer" | "shell";
    missile?: boolean;
    strafe?: boolean;
    orbital?: boolean;
    sdn?: string;
    dd?: string;
    ca?: string;
    exo?: string;
    cv?: string;
    hcf?: string;
    /** PAX relic unit id of the shooter (`data-relic`); `tyrantslament` gets its own shot. */
    relic?: string;
  },
  n: number,
): ShotKind {
  if (s.orbital) return "plasma"; // bombardowanie z orbity: zawsze lanca plazmy
  if (s.ground) return s.ground;
  // PAX relic Tyrant's Lament (T-0177/T-0179): every die it rolls - combat and AFB - is its own round.
  if (s.relic === TYRANT) return "tyrant";
  if (s.afb) return "flak";
  if (s.sun) return "sun"; // war sun: słoneczny ogień
  if (s.missile) return "missile";
  if (s.strafe) return "plasma";
  // Super Dreadnought: every die is a bolt from its plasma batteries (lore: "plasma batteries").
  if (s.sdn) return "plasma";
  // U1 destroyers (T-0142): every die is the unit's own round (look in CSS under `data-dd`).
  if (s.dd) return "plasma";
  // U1 cruisers (T-0144): the Saturn Engine's fusion lance is a beam that pushes out to the target;
  // the Corsair fires a dart (looks in CSS under `data-ca`). Never a missile.
  if (s.ca) return s.ca.startsWith("se") ? "laser" : "plasma";
  // Exotrireme (T-0145): every die is a carapace slug from the ventral bay (look under `data-exo`).
  if (s.exo) return "plasma";
  // Advanced Carrier (T-0146): every die is an assault boat (II: a drop pod), never the carrier
  // missile; Hybrid Crystal Fighter: a crystal sliver (looks under `data-cv` / `data-hcf`).
  if (s.cv || s.hcf) return "plasma";
  return n % 3 === 0 ? "laser" : "plasma";
}

/* Czas lotu pocisku (ms) — spójny z animacją `beamTravel` w CSS. */
const TRAVEL_MS = 900;

/* Grafika tła pola bitwy (podmienna przez użytkownika): plik w `assets/extra/`, serwowany
   przez backend pod `/static`. Brak pliku = brak obrazka (bez placeholdera). */
export const BATTLE_BACKGROUND: Record<"space" | "ground", string> = {
  space: "/static/extra/battle_background.jpg",
  ground: "/static/extra/battle_ground.jpg",
};

type Shot = {
  id: string;
  weapon?: Weapon;
  x1: number;
  y1: number;
  tx: number;
  ty: number;
  len: number;
  angle: number;
  hit: boolean;
  afb: boolean;
  delayMs: number;
  /** Strona, do której leci pocisk (cel). */
  target: "left" | "right";
  /** asyncId trafianej jednostki (dźwięk trafienia: pancerz mecha vs piechota). */
  targetBase: string;
  /** Element trafianej jednostki (reakcja na trafienie). */
  victim?: Element;
  /** Strzela okręt ciężki (war sun / flagowiec / dreadnought). */
  heavy: boolean;
  /** Strzela war sun (własny efekt: kula żaru z ładowaniem). */
  sun: boolean;
  /** Prototype War Sun Muaat (poziom "1"/"2") — gorętsza kula, większa pożoga. */
  proto?: string;
  /** Super Dreadnought (L1Z1X, level "1"/"2"): plasma battery bolts, never a missile. */
  sdn?: string;
  /** Fired from a Super Dreadnought II relay point beside the hull (`relayOrigin`). */
  relay?: boolean;
  /** U1 infantry look of the shooter ("letani:1", "legion:2", "specops:1", ...; T-0141). */
  inf?: string;
  /** U1 destroyer look of the shooter ("swa:1", "exile:2", "link:1", ...; T-0142). */
  dd?: string;
  /** U1 cruiser look of the shooter ("se:1", "se:2", "corsair"; T-0144). */
  ca?: string;
  /** U1 Hel-Titan look of the shooter ("ht:1", "ht:2"; T-0144). */
  pd?: string;
  /** U1 Exotrireme level of the shooter ("1", "2"; T-0145). */
  exo?: string;
  /** U1 Advanced Carrier level of the shooter ("1", "2"; T-0146). */
  cv?: string;
  /** U1 Hybrid Crystal Fighter level of the shooter ("1", "2"; T-0146). */
  hcf?: string;
  /** PAX relic unit id of the shooter (`data-relic`; T-0177): the Tyrant's Lament shot. */
  relic?: string;
  /** Tyrant's Lament only (T-0179): its centre and box when it fires, for the broadside guns. */
  gun?: { x: number; y: number; w: number; h: number };
  /** Walka naziemna: kula smugowa albo pocisk artylerii (łukiem). */
  ground?: "tracer" | "shell";
  /** Znak łuku pocisku artylerii (−1, gdy tor biegnie w lewo). */
  arc: number;
  /** Rakieta: leci łukiem (punkt kontrolny krzywej) i zostawia smugę dymu. */
  missile: boolean;
  /** Fired by a fighter in an attack run (only while the ships manoeuvre). */
  strafe?: boolean;
  /** Bombardowanie z orbity w walce naziemnej (Harrow): lanca z góry pola, krater na ziemi. */
  orbital?: boolean;
  cx: number;
  cy: number;
};

/** Duży rozbłysk w środku pola strony, która dostaje trafienia. */
type Blast = {
  id: string;
  x: number;
  y: number;
  delayMs: number;
  power: number;
};

/** A shift in field px: how far a point has to travel to reach its new time. */
type Move = { x: number; y: number };

/**
 * T-0194: a broadside round whose time the regroup moved is moved in space by the same amount -
 * `move.launch` for the hull it leaves, `move.land` for the point it reaches. The path stays the
 * same shape; only its ends slide along the motion of the shooter and of the target.
 */
function retime(s: Shot, move: { launch: Move; land: Move }): Shot {
  const x1 = s.x1 + move.launch.x;
  const y1 = s.y1 + move.launch.y;
  const tx = s.tx + move.land.x;
  const ty = s.ty + move.land.y;
  const dx = tx - x1;
  const dy = ty - y1;
  return {
    ...s,
    x1,
    y1,
    tx,
    ty,
    len: Math.hypot(dx, dy) || 1,
    angle: (Math.atan2(dy, dx) * 180) / Math.PI,
    // The gun furniture (broadside spread) is rigid with the hull, so it slides with it.
    gun: s.gun ? { ...s.gun, x: s.gun.x + move.launch.x, y: s.gun.y + move.launch.y } : undefined,
    // A Tyrant round is never a missile, so the arc control point is never read; slide it anyway.
    cx: s.cx + (move.launch.x + move.land.x) / 2,
    cy: s.cy + (move.launch.y + move.land.y) / 2,
  };
}

/**
 * T-0194: the flight is planned for the times the rounds had before `tyrantBroadside` (T-0179)
 * regrouped them into a broadside, so a regrouped round would reach the point its target had
 * already left - its bolt, hit flinch and sound would drift apart. Re-aims every moved round at the
 * place its target will be when it lands and the place its own hull will be when it fires, off the
 * plan the director just made (`locate`). Anything whose time did not change is returned as planned.
 */
function retimeBroadside(
  list: Shot[],
  plans: Map<string, PlannedShot>,
  flight: FlightDirector | null,
): Shot[] {
  // A director that cannot sample a unit's place (a hand-made one in tests) leaves the plan alone.
  if (!flight || typeof flight.locate !== "function") return list;
  const move = (key: string, fromMs: number, toMs: number): Move => {
    const el = flight.element(key);
    const from = el ? flight.locate(el, fromMs) : null;
    const to = el ? flight.locate(el, toMs) : null;
    return from && to ? { x: to.x - from.x, y: to.y - from.y } : { x: 0, y: 0 };
  };
  return list.map((s) => {
    const plan = plans.get(s.id);
    if (!plan || s.delayMs === plan.delayMs) return s;
    const travelMs = travelOf(s);
    return retime(s, {
      launch: move(plan.shooter, plan.delayMs, s.delayMs),
      land: move(plan.target, plan.delayMs + travelMs, s.delayMs + travelMs),
    });
  });
}

/**
 * Warstwa salwy: każdy pocisk startuje z KONKRETNEGO okrętu (typ, który rzucał kością) i
 * leci do okrętu przeciwnika — trafienie kończy się rozbłyskiem na celu, pudło mija cel.
 * Położenia mierzymy z DOM (atrybuty ``data-ship-side``/``data-ship-base`` okrętów) w chwili
 * salwy, względem pola bitwy. AFB celuje w myśliwce, gdy są.
 */
export function VolleyLayer({
  volley,
  fieldRef,
  ground,
  flight,
}: {
  /** Flies the ships: it plans who fires from where. Null = the ships stand still, measure them. */
  flight: FlightDirector | null;
  volley: Volley | null;
  fieldRef: RefObject<HTMLDivElement | null>;
  /** Walka naziemna: kule smugowe i artyleria zamiast laserów i plazmy. */
  ground: boolean;
}) {
  const [shots, setShots] = useState<{
    id: number;
    list: Shot[];
    blasts: Blast[];
    smoke: SmokeTrail[];
    /** Size of the field at the volley - the smoke canvas takes it instead of measuring again. */
    size: { width: number; height: number };
  } | null>(null);

  useLayoutEffect(() => {
    const field = fieldRef.current;
    if (!volley || !field) return;
    // `own` = a U1 unit with its own round (Super Dreadnought, faction cruiser): never a missile.
    const armsOf = (base: string, bolt: Bolt, own?: string) => ({
      afb: volley.phase === "AFB",
      heavy: HEAVY_BASES.has(base) || (ground && base === "mf"),
      ground: ground ? groundWeapon(base) : undefined,
      missile:
        !ground &&
        volley.phase !== "AFB" &&
        !own &&
        (MISSILE_BASES.has(base) || (base === "dn" && bolt.shot % 2 === 1)),
      strafe: !ground && flight !== null && volley.phase !== "AFB" && base === "ff",
    });
    // The field is measured FIRST and in full - the field box, both formation zones and every
    // ship, one rect each: this is the one layout the roll needs anyway, and the ships must be
    // there before anything is written (the planner and the recoil write styles below). Ships are
    // needed even when the planner places the shots: a plan shorter than the salvo (a side missing
    // in the director) leaves bolts that are drawn from the DOM.
    const m = measureField(field);
    // Moving ships: the planner knows where the shooter is when it fires and where the target is
    // when the shot arrives.
    const planned = flight?.launch(volley, (shooter, bolt) => {
      const el = flight.element(shooter.key);
      return travelOf(armsOf(shooter.asyncId, bolt, sdnOf(el) ?? caOf(el) ?? exoOf(el) ?? cvOf(el)));
    });
    const shotOf = new Map<string, PlannedShot>((planned ?? []).map((p) => [p.bolt.id, p]));
    const center = (el: Element) => {
      const p = m.placed.get(el);
      return p ? { x: p.x, y: p.y } : { x: 0, y: 0 };
    };
    const ships = (side: string) => m.bySide.get(side) ?? [];
    const shipsOf = (side: string, base: string) => m.byBase.get(`${side}|${base}`) ?? [];
    // Tyrant's Lament rounds regroup into broadsides of three (T-0179) before sounds and flinches
    // are timed, so everything below follows the regrouped times.
    const fired = volley.bolts.flatMap((bolt): Shot[] => {
      const enemy = bolt.from === "left" ? "right" : "left";
      const own = shipsOf(bolt.from, bolt.baseType);
      const fighters =
        volley.phase === "AFB" ? shipsOf(enemy, "fighter") : [];
      // AFB celuje WYŁĄCZNIE w myśliwce (brak myśliwców = brak strzałów).
      const targets = volley.phase === "AFB" ? fighters : ships(enemy);
      const plan = shotOf.get(bolt.id);
      const shooterEl = plan && flight?.element(plan.shooter);
      const targetEl = plan && flight?.element(plan.target);
      if (plan && shooterEl && targetEl) {
        const base = shooterEl.getAttribute("data-base") ?? "";
        const sdn = sdnOf(shooterEl);
        const inf = infOf(shooterEl);
        const dd = ddOf(shooterEl);
        const ca = caOf(shooterEl);
        const pd = pdOf(shooterEl);
        const exo = exoOf(shooterEl);
        const proto = protoOf(shooterEl);
        const cv = cvOf(shooterEl);
        const hcf = hcfOf(shooterEl);
        const relic = relicOf(shooterEl);
        const arms = armsOf(base, bolt, sdn ?? ca ?? exo ?? cv);
        if (arms.ground && !inf?.startsWith("legion") && !pd) {
          recoil(shooterEl, arms.ground, bolt.from === "left" ? -1 : 1, plan.delayMs);
        }
        const sp = m.placed.get(shooterEl);
        const shipSize = Math.min(sp?.w ?? 60, sp?.h ?? 60);
        // The shooter's centre when it fires: the planner's own, or back from the muzzle by the
        // planner's muzzle reach (0.4 of the width, `manoeuvres.ts`).
        const gun = plan.gun ?? backFrom(plan.from, plan.to, (sp?.w ?? 0) * 0.4);
        const hull = sp ? { ...gun, w: sp.w, h: sp.h } : undefined;
        const from = originOf(plan.from, plan.to, shipSize, bolt.shot, { sdn, inf, dd, ca, pd, exo, proto, cv, hcf }, hull);
        const dx = plan.to.x - from.x;
        const dy = plan.to.y - from.y;
        const len = Math.hypot(dx, dy) || 1;
        if (exo && from.relay) {
          ram(shooterEl, dx / len, dy / len, Math.hypot(from.x - plan.from.x, from.y - plan.from.y), plan.delayMs);
        }
        const angle = (Math.atan2(dy, dx) * 180) / Math.PI;
        const bow = (bolt.shot % 2 === 0 ? 1 : -1) * len * (0.16 + Math.random() * 0.12);
        return [
          {
            ...arms,
            id: bolt.id,
            weapon: bolt.weapon,
            x1: from.x,
            y1: from.y,
            relay: from.relay || undefined,
            tx: plan.to.x,
            ty: plan.to.y,
            len,
            angle,
            arc: Math.abs(angle) > 90 ? -1 : 1,
            hit: bolt.hit,
            delayMs: plan.delayMs,
            target: enemy,
            targetBase: targetEl.getAttribute("data-base") ?? "",
            victim: targetEl,
            sun: base === "ws",
            proto,
            sdn,
            inf,
            dd,
            ca,
            pd,
            exo,
            cv,
            hcf,
            relic,
            gun: relic === TYRANT ? hull : undefined,
            cx: (from.x + plan.to.x) / 2 + (-dy / len) * bow,
            cy: (from.y + plan.to.y) / 2 + (dx / len) * bow,
          },
        ];
      }
      if (volley.phase === "BOMBARDMENT") {
        // Statki bombardujące są na orbicie (poza polem walki naziemnej): lanca plazmy spada
        // z góry pola na siły naziemne obrońcy; pudło rozrywa ziemię obok.
        if (targets.length === 0) return [];
        const victim = targets[Math.floor(Math.random() * targets.length)];
        const to = center(victim);
        const tx = bolt.hit ? to.x : to.x + (Math.random() - 0.5) * 110;
        const ty = bolt.hit ? to.y : to.y + 30 + Math.random() * 30;
        const x1 = tx + (Math.random() - 0.5) * 140;
        const y1 = -40;
        const dx = tx - x1;
        const dy = ty - y1;
        return [
          {
            id: bolt.id,
            x1,
            y1,
            tx,
            ty,
            len: Math.hypot(dx, dy),
            angle: (Math.atan2(dy, dx) * 180) / Math.PI,
            arc: 1,
            hit: bolt.hit,
            afb: false,
            delayMs: bolt.delayMs,
            target: enemy,
            targetBase: victim.getAttribute("data-base") ?? "",
            victim,
            heavy: true,
            sun: false,
            missile: false,
            orbital: true,
            cx: (x1 + tx) / 2,
            cy: (y1 + ty) / 2,
          },
        ];
      }
      // A roll entry of no unit on this side is not a ship's roll (relic dice such as The Crown
      // of Thalnos): it stays on the dice table and in the roll table, and no hull fires it.
      if (own.length === 0 || targets.length === 0) return [];
      const shooter = own[bolt.shot % own.length];
      const center0 = center(shooter);
      // A war sun still in its wormhole is no target while there is another one.
      const seen = volley.sunless?.includes(enemy) ? targets.filter((el) => el.dataset.base !== "ws") : targets;
      const among = seen.length > 0 ? seen : targets;
      const victim = among[Math.floor(Math.random() * among.length)];
      const to = center(victim);
      // Pudło: pocisk mija cel (odchylenie w pionie i poziomie).
      const tx = bolt.hit ? to.x : to.x + (Math.random() - 0.5) * 90;
      const ty = bolt.hit
        ? to.y
        : to.y + (Math.random() < 0.5 ? -1 : 1) * (36 + Math.random() * 46);
      // Strzał wychodzi z KRAWĘDZI okrętu (od strony wroga), nie ze środka sprite'a.
      const sr = m.placed.get(shooter);
      const reach = Math.min(sr?.w ?? 0, sr?.h ?? 0) * 0.42;
      const d0 = Math.hypot(tx - center0.x, ty - center0.y) || 1;
      // Walka naziemna: piechota strzela seriami z karabinu, mech to „ciężka artyleria"
      // (większy pocisk, wolniejszy, większy wybuch, odrzut przy wystrzale).
      const base = shooter.dataset.base ?? "";
      const heavy = HEAVY_BASES.has(base) || (ground && base === "mf");
      const weapon = ground ? groundWeapon(base) : undefined;
      const inf = infOf(shooter);
      const pd = pdOf(shooter);
      const ca = caOf(shooter);
      // Crimson Legionnaire "marches through artillery fire without breaking stride" (cl2
      // flavour text): no recoil when it fires. Hel-Titan: "armored legs built to hold the ground"
      // (titans_pds flavour text) - the monolith does not rock either.
      if (weapon && !inf?.startsWith("legion") && !pd) {
        recoil(shooter, weapon, bolt.from === "left" ? -1 : 1, bolt.delayMs);
      }
      const sdn = sdnOf(shooter);
      const edge = {
        x: center0.x + ((tx - center0.x) / d0) * reach,
        y: center0.y + ((ty - center0.y) / d0) * reach,
      };
      const shipSize = Math.min(sr?.w ?? 60, sr?.h ?? 60);
      const dd = ddOf(shooter);
      const exo = exoOf(shooter);
      const proto = protoOf(shooter);
      const cv = cvOf(shooter);
      const hcf = hcfOf(shooter);
      const relic = relicOf(shooter);
      const from = originOf(
        edge,
        { x: tx, y: ty },
        shipSize,
        bolt.shot,
        { sdn, inf, dd, ca, pd, exo, proto, cv, hcf },
        sr ? { ...center0, w: sr.w, h: sr.h } : undefined,
      );
      const dx = tx - from.x;
      const dy = ty - from.y;
      const angle = (Math.atan2(dy, dx) * 180) / Math.PI;
      if (exo && from.relay) {
        const d = Math.hypot(dx, dy) || 1;
        ram(shooter, dx / d, dy / d, Math.hypot(from.x - edge.x, from.y - edge.y), bolt.delayMs);
      }
      const missile =
        !ground &&
        volley.phase !== "AFB" &&
        !sdn &&
        !ca &&
        !exo &&
        !cv &&
        (MISSILE_BASES.has(base) || (base === "dn" && bolt.shot % 2 === 1));
      // Łuk rakiety: punkt kontrolny odsunięty w bok od połowy toru (na przemian góra/dół).
      const len0 = Math.hypot(dx, dy) || 1;
      const bow =
        (bolt.shot % 2 === 0 ? 1 : -1) * len0 * (0.16 + Math.random() * 0.12);
      return [
        {
          id: bolt.id,
          weapon: bolt.weapon,
          x1: from.x,
          y1: from.y,
          relay: from.relay || undefined,
          tx,
          ty,
          len: Math.hypot(dx, dy),
          angle,
          arc: Math.abs(angle) > 90 ? -1 : 1,
          ground: weapon,
          hit: bolt.hit,
          afb: volley.phase === "AFB",
          delayMs: bolt.delayMs,
          target: enemy,
          targetBase: victim.getAttribute("data-base") ?? "",
          victim,
          heavy,
          sun: shooter.getAttribute("data-base") === "ws",
          // Prototype War Sun (Muaat, T-0145): a prominence instead of the sun ball (level 1/2).
          proto,
          sdn,
          inf,
          dd,
          ca,
          pd,
          exo,
          cv,
          hcf,
          relic,
          gun: relic === TYRANT && sr ? { ...center0, w: sr.w, h: sr.h } : undefined,
          missile,
          cx: (from.x + tx) / 2 + (-dy / len0) * bow,
          cy: (from.y + ty) / 2 + (dx / len0) * bow,
        },
      ];
    });
    // T-0194: the broadside regrouped some rounds after the flight was planned for their old time -
    // re-aim those at the moment they now leave, so bolt, flinch and sound meet on the target.
    const list = retimeBroadside(tyrantBroadside(fired), shotOf, flight);
    // Rozbłysk w środku formacji każdej strony, która została trafiona (siła ~ liczba trafień).
    const blasts = (["left", "right"] as const).flatMap((side): Blast[] => {
      // Planned shots burst on the ship they hit; a fireball between the ships would hide them.
      if (volley.phase === "AFB" || planned) return [];
      // The Tyrant's Lament silences, it does not burn (T-0179): its hits add no fireball.
      const hits = list.filter((s) => s.hit && s.target === side && !s.weapon && !isTyrantShot(s));
      const zone = m.zones.get(side);
      if (hits.length === 0 || !zone) return [];
      const c = center(zone);
      const last = Math.max(...hits.map((h) => h.delayMs));
      return [
        {
          id: `${volley.id}-blast-${side}`,
          x: c.x,
          y: c.y,
          delayMs: last + TRAVEL_MS,
          power: Math.min(hits.length, 6),
        },
      ];
    });
    // Seria piechoty = kilka kul tuż po sobie (dźwięk serii gra raz, na pierwszą kulę).
    // Crimson Legionnaire and Spec Ops fire ONE round per die (a sealed crimson pulse; an aimed
    // shot), not a burst (T-0141).
    const rendered = list.flatMap((s) =>
      s.ground === "tracer" && !/^(legion|specops):/.test(s.inf ?? "")
        ? Array.from({ length: BURST }, (_, k) => ({
            ...s,
            id: `${s.id}-b${k}`,
            delayMs: s.delayMs + k * BURST_GAP_MS,
            ty: s.ty + (k - 1) * 3,
          }))
        : [s],
    );
    const smoke = rendered
      .filter((s) => s.missile)
      .map((s) => ({
        from: { x: s.x1, y: s.y1 },
        bend: { x: s.cx, y: s.cy },
        to: { x: s.tx, y: s.ty },
        delayMs: s.delayMs,
      }));
    setShots({ id: volley.id, list: rendered, blasts, smoke, size: { width: m.width, height: m.height } });

    // DŹWIĘKI salwy zsynchronizowane z animacją (wylot, trafienie). Limit, żeby duża
    // salwa nie zamieniła się w ścianę hałasu.
    const timers: number[] = [];
    let heard = 0;
    let impacts = 0;
    list.forEach((s, n) => {
      const pan = s.target === "right" ? -0.6 : 0.6; // strzela strona przeciwna do celu
      if (heard < 12 || s.heavy) {
        heard += 1;
        const kind = shotKind(s, n);
        const own = unitShotSound(s);
        timers.push(
          window.setTimeout(() => {
            if (own) {
              playBattleSound(own.name, {
                pan,
                gain: own.gain,
                rate: own.rate,
              });
              return;
            }
            playBattleSound(
              // Rodzaj broni = nazwa dźwięku; war sun ma własny „sunfire", piechota serię
              // z karabinu, mech wystrzał z działa. (The Tyrant's Lament has its own, above.)
              kind === "sun"
                ? "sunfire"
                : kind === "tracer"
                  ? "rifle"
                  : kind === "shell"
                    ? "mechCannon"
                    : kind === "tyrant"
                      ? "plasma"
                      : kind,
              {
                pan,
                ...(legionMuffle(s.inf) ?? {
                  heavy: s.heavy && !s.ground,
                  gain: kind === "tracer" ? 0.45 : s.heavy ? 1 : 0.55,
                }),
              },
            );
          }, s.delayMs),
        );
        // Advanced Carrier II drop pod (T-0159): a short flak burst at each of the two gun bursts
        // the T-0146 look blooms on the pod's way (delay + 0.36 s and + 0.56 s).
        if (s.cv === "2" && s.relay) {
          for (const at of [360, 560]) {
            timers.push(
              window.setTimeout(
                () => playBattleSound("flak", { pan, gain: 0.25 }),
                s.delayMs + at,
              ),
            );
          }
        }
      }
      if (s.sun && s.hit) {
        timers.push(
          window.setTimeout(
            () => playBattleSound("explosion", { pan: -pan, gain: 0.7 }),
            s.delayMs + TRAVEL_MS,
          ),
        );
      }
      // Trafiona jednostka błyska i szarpie się w chwili trafienia (siła wg broni).
      if (s.hit && s.victim) {
        flinch(s.victim, s.target === "left" ? -1 : 1, s.delayMs + travelOf(s), s.heavy || s.sun);
      }
      // Trafienie: kula w ciało/pancerz, pocisk działa wybucha na ziemi (także przy pudle).
      const lands = s.hit || s.ground === "shell" || s.orbital;
      if (lands && impacts < 8) {
        impacts += 1;
        const sound =
          s.ground === "shell" || s.orbital
            ? "groundBlast"
            : s.ground === "tracer"
              ? s.targetBase === "mf"
                ? "armorHit"
                : "bulletHit"
              : "impact";
        timers.push(
          window.setTimeout(
            () =>
              playBattleSound(sound, {
                pan: -pan,
                heavy: s.heavy && !s.ground,
                gain: s.afb ? 0.4 : s.ground === "tracer" ? 0.5 : s.hit ? 0.8 : 0.55,
              }),
            s.delayMs + travelOf(s),
          ),
        );
      }
    });
    return () => timers.forEach((t) => window.clearTimeout(t));
  }, [volley, fieldRef, ground, flight]);

  if (!volley || !shots || shots.id !== volley.id) return null;
  return (
    <div className={styles.volleyLayer} aria-hidden="true">
      <BattleSmoke trails={shots.smoke} flightMs={MISSILE_MS} size={shots.size} />
      {shots.list
        .filter((s) => s.missile)
        .flatMap((s) => {
          const path = `path('M ${s.x1.toFixed(1)} ${s.y1.toFixed(1)} Q ${s.cx.toFixed(1)} ${s.cy.toFixed(1)} ${s.tx.toFixed(1)} ${s.ty.toFixed(1)}')`;
          const vars = {
            "--path": path,
            "--rgb":
              s.target === "left" ? "var(--right-rgb)" : "var(--left-rgb)",
            "--delay": `${s.delayMs}ms`,
            "--travel": `${MISSILE_MS}ms`,
          };
          return [
            <span
              key={`${s.id}-missile`}
              className={styles.missile}
              data-hit={s.hit || undefined}
              style={vars as CSSProperties}
            />,
          ];
        })}
      {shots.list.map((s, n) => s.weapon ? (
        <SignatureShot key={s.id} weapon={s.weapon} x1={s.x1} y1={s.y1} len={s.len}
          angle={s.angle} delayMs={s.delayMs} travelMs={travelOf(s)} hit={s.hit} afb={s.afb} />
      ) : isTyrantShot(s) ? (
        // Tyrant's Lament (T-0179): its own round on the shared beam geometry - no side colour.
        <span
          key={s.id}
          className={`${styles.beam} ${tyrantFx.shot}`}
          data-kind="tyrant"
          data-hit={s.hit || undefined}
          data-afb={s.afb || undefined}
          style={
            {
              left: s.x1,
              top: s.y1,
              width: s.len,
              transform: `rotate(${s.angle}deg)`,
              "--len": `${s.len}px`,
              "--delay": `${s.delayMs}ms`,
            } as CSSProperties
          }
        >
          <span className={tyrantFx.trace} />
          <span className={tyrantFx.needle} />
        </span>
      ) : (
        <span
          key={s.id}
          className={styles.beam}
          hidden={s.missile || undefined}
          data-kind={shotKind(s, n)}
          data-proto={s.proto}
          data-sdn={s.sdn}
          data-inf={s.inf}
          data-dd={s.dd}
          data-ca={s.ca}
          data-pd={s.pd}
          data-exo={s.exo}
          data-cv={s.cv}
          data-hcf={s.hcf}
          data-off-hull={s.relay || undefined}
          data-orbital={s.orbital || undefined}
          data-heavy={s.heavy || undefined}
          data-hit={s.hit || undefined}
          data-afb={s.afb || undefined}
          data-strafe={s.strafe || undefined}
          style={
            {
              left: s.x1,
              top: s.y1,
              width: s.len,
              transform: `rotate(${s.angle}deg)`,
              "--len": `${s.len}px`,
              "--rgb":
                s.target === "left" ? "var(--right-rgb)" : "var(--left-rgb)",
              "--delay": `${s.delayMs}ms`,
              "--arc": s.arc,
            } as CSSProperties
          }
        >
          <span className={styles.beamCore} />
          <span className={styles.beamLaser} />
        </span>
      ))}
      {shots.list.flatMap((s, n) => {
        // Prototype War Sun (T-0145): the shot is a stream of plasma blobs along a prominence.
        const look = s.sun && !s.afb ? s.proto : undefined;
        if (look !== "1" && look !== "2") return [];
        const { blobs, gapMs } = PROMINENCE[look];
        return [
          <span
            key={`${s.id}-prominence`}
            className={styles.prominence}
            data-proto={look}
            data-off-hull={s.relay || undefined}
            data-hit={s.hit || undefined}
            style={
              {
                "--path": prominencePath(s, n),
                "--delay": `${s.delayMs}ms`,
                "--travel": `${TRAVEL_MS}ms`,
              } as CSSProperties
            }
          >
            {Array.from({ length: blobs }, (_, k) => (
              <i
                key={k}
                style={{ "--k": k, "--blob-delay": `${s.delayMs + k * gapMs}ms` } as CSSProperties}
              />
            ))}
          </span>,
        ];
      })}
      {shots.list.map((s) => isTyrantShot(s) ? (
        // Tyrant's Lament (T-0179): a hairline warp slit opens on the hull across the line of fire.
        <span
          key={`${s.id}-muzzle`}
          className={tyrantFx.muzzle}
          data-ty-muzzle=""
          data-afb={s.afb || undefined}
          style={
            {
              left: s.x1,
              top: s.y1,
              "--angle": `${s.angle}deg`,
              "--delay": `${s.delayMs - TYRANT_SLIT_LEAD_MS}ms`,
            } as CSSProperties
          }
        />
      ) : (
        <span
          key={`${s.id}-muzzle`}
          className={styles.muzzle}
          data-sun={s.sun || undefined}
          data-proto={s.proto}
          data-sdn={s.sdn}
          data-relay={s.relay || undefined}
          data-inf={s.inf}
          data-dd={s.dd}
          data-ca={s.ca}
          data-pd={s.pd}
          data-exo={s.exo}
          data-cv={s.cv}
          data-hcf={s.hcf}
          data-afb={s.afb || undefined}
          data-ground={s.ground}
          style={
            {
              left: s.x1,
              top: s.y1,
              // Direction of the shot, for muzzles drawn along it (Saturn Engine II closing dash).
              "--angle": `${s.angle}deg`,
              // War sun „ładuje" żar ~0,6 s przed wystrzałem; a Super Dreadnought II relay eye
              // opens 0.25 s before its bolt.
              "--delay": `${s.sun ? s.delayMs - 600 : s.relay ? s.delayMs - 250 : s.delayMs}ms`,
            } as CSSProperties
          }
        />
      ))}
      {shots.blasts.map((b) => (
        <span
          key={b.id}
          className={styles.blast}
          style={
            {
              left: b.x,
              top: b.y,
              "--delay": `${b.delayMs}ms`,
              "--power": b.power,
            } as CSSProperties
          }
        />
      ))}
      {shots.list
        .filter((s) => s.ground === "shell" || s.orbital)
        .map((s) => (
          <span
            key={`${s.id}-crater`}
            className={styles.crater}
            data-heavy={s.heavy || undefined}
            style={
              {
                left: s.tx,
                top: s.ty,
                "--delay": `${s.delayMs + travelOf(s)}ms`,
              } as CSSProperties
            }
          />
        ))}
      {shots.list
        .filter((s) => !s.weapon && (s.hit || s.ground === "shell" || s.orbital))
        .map((s) => isTyrantShot(s) ? (
          // Tyrant's Lament (T-0179): a cold flash and a ring that close in on the hit - no fire.
          <span
            key={`${s.id}-impact`}
            className={tyrantFx.impact}
            data-ty-impact=""
            data-afb={s.afb || undefined}
            style={{ left: s.tx, top: s.ty, "--delay": `${s.delayMs + travelOf(s)}ms` } as CSSProperties}
          />
        ) : (
          <span
            key={`${s.id}-impact`}
            className={styles.impact}
            data-miss={!s.hit || undefined}
            data-afb={s.afb || undefined}
            data-sun={s.sun || undefined}
            data-proto={s.proto}
            data-sdn={s.sdn}
            data-inf={s.inf}
            data-dd={s.dd}
            data-ca={s.ca}
            data-pd={s.pd}
            data-exo={s.exo}
            data-cv={s.cv}
            data-hcf={s.hcf}
            // Hit of an off-hull shot of a T-0145 / T-0146 unit (Exotrireme II ram, Prototype War Sun
            // II slag, Advanced Carrier II drop pod, Hybrid Crystal Fighter II hard turn).
            data-relay-hit={s.relay && (s.exo || s.proto || s.cv || s.hcf) ? "" : undefined}
            data-missile={s.missile || undefined}
            data-strafe={s.strafe || undefined}
            data-ground={s.ground || undefined}
            data-heavy={s.heavy || undefined}
            style={
              {
                left: s.tx,
                top: s.ty,
                "--delay": `${s.delayMs + travelOf(s)}ms`,
                // Towards the shooter's side (Corsair prize glints fly back to it).
                "--back": s.target === "right" ? -1 : 1,
              } as CSSProperties
            }
          />
        ))}
    </div>
  );
}
