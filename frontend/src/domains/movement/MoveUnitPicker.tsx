import { useCallback, useEffect, useRef, type CSSProperties, type MouseEvent } from "react";
import { IconPackage, IconPlaylistAdd, IconX } from "@tabler/icons-react";
import { useAppStore } from "@/state/appStore";
import { Unit } from "@/shared/ui/Unit";
import { getPlanetData } from "@/entities/lookup/planets";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import type { Tile } from "@/entities/game/types";
import { DraftGalvanized } from "./DraftGalvanized";
import { useLegEditor } from "./useLegEditor";
import { TABLE_SCROLLER_ATTR } from "@/domains/navigation/tableNav";
import { TUTORIAL_ATTR, TUTORIAL_TARGETS } from "@/domains/tutorial/targets";
import { asyncOfBase, pickKey, shipMax, type PickTarget } from "./routeTypes";
import { buttonClass } from "@/ds";
import styles from "./MoveUnitPicker.module.css";

/** Pointer travel (screen px) above which a press is a map pan, not a click away. */
const DRAG_SLOP = 6;

const stopNative = (e: Event) => e.stopPropagation();

/** The board itself: the map scroller, without the route targets, player areas and windows in it. */
const onBoard = (target: EventTarget | null) =>
  target instanceof Element &&
  target.closest(`[${TABLE_SCROLLER_ATTR}]`) !== null &&
  target.closest(
    `[data-route-pick], [${TUTORIAL_ATTR}="${TUTORIAL_TARGETS.boardHud}"], [data-docked], [data-draggable-panel], [role='dialog']`,
  ) === null;

type Card = {
  target: PickTarget;
  asyncId: string;
  name: string;
  /** Planet the unit is on ("Space" is not shown). */
  zoneLabel?: string;
  disabled?: boolean;
  reason?: string;
};

/**
 * Unit picker anchored NEXT TO the source system on the map (Move Ships step, RULES.md 32.4).
 * Clicking a glowing source system opens an EMPTY leg; this bar shows one square card per ship
 * type there and per fighter / ground force stack (planet name under the planet's units).
 * Card click +1 (wraps to 0 when full, Shift = all), right click -1, the counter's × clears it.
 * "Add" stages the leg into the flight plan (route arrow + unit count on the map); × / Escape /
 * a click on the empty board drops the unstaged leg, so nothing unwanted stays in the plan. Route details
 * (waypoints, alternatives, cargo picked up en route) stay in the tactical window's leg editor,
 * which edits the same draft (``useLegEditor``).
 */
export function MoveUnitPicker({
  tiles,
  contentSize,
  mapZoom,
}: {
  tiles: Tile[];
  contentSize: { width: number; height: number };
  mapZoom: number;
}) {
  const gravityDrive = useAppStore((s) => s.gravityDrive);
  const tempesta = useAppStore((s) => s.tempesta);
  const imperator = useAppStore((s) => s.imperator);
  const closeMoveDraft = useAppStore((s) => s.closeMoveDraft);
  const leg = useLegEditor({ gravityDrive, tempesta, imperator });
  const { draft, route } = leg;
  const barRef = useRef<HTMLDivElement | null>(null);
  // The map pans on a NATIVE bubbling mousedown (dragscroll): stop it at the bar so picking
  // units never drags the board.
  const setBar = useCallback((el: HTMLDivElement | null) => {
    barRef.current?.removeEventListener("mousedown", stopNative, true);
    barRef.current?.removeEventListener("touchstart", stopNative, true);
    barRef.current = el;
    if (!el) return;
    el.addEventListener("mousedown", stopNative, true);
    el.addEventListener("touchstart", stopNative, { capture: true, passive: true });
  }, []);
  const open = draft !== null;

  // A click on the empty board drops the leg that was never added to the plan. A map pan, a
  // Ctrl + click (it selects units), the tactical panel, the hand or any window does not.
  useEffect(() => {
    if (!open) return;
    let down: { x: number; y: number; target: EventTarget | null } | null = null;
    const away = (target: EventTarget | null) =>
      onBoard(target) && barRef.current?.contains(target as Node) !== true;
    const onDown = (e: PointerEvent) => {
      down = e.button === 0 && !e.ctrlKey ? { x: e.clientX, y: e.clientY, target: e.target } : null;
    };
    const onUp = (e: PointerEvent) => {
      const start = down;
      down = null;
      if (!start || !away(start.target)) return;
      if (Math.hypot(e.clientX - start.x, e.clientY - start.y) > DRAG_SLOP) return;
      useAppStore.getState().closeMoveDraft();
    };
    document.addEventListener("pointerdown", onDown, true);
    document.addEventListener("pointerup", onUp, true);
    return () => {
      document.removeEventListener("pointerdown", onDown, true);
      document.removeEventListener("pointerup", onUp, true);
    };
  }, [open]);

  if (!draft) return null;
  const tile = tiles.find((t) => t.position === draft.from);
  if (!tile) return null;

  const cards: Card[] = [
    ...(route?.ships ?? []).map((s) => {
      const asyncId = asyncOfBase(s.baseType);
      return {
        target: {
          kind: "ship" as const,
          position: draft.from,
          zone: "space",
          baseType: s.baseType,
          max: shipMax(s),
        },
        asyncId,
        name: leg.unitName(asyncId),
        disabled: !s.reachable,
        reason: s.reachable ? undefined : s.reason || "out of range",
      };
    }),
    ...(route?.cargo ?? [])
      .filter((c) => c.position === draft.from)
      .map((c) => {
        const asyncId = asyncOfBase(c.baseType);
        return {
          target: {
            kind: "cargo" as const,
            position: c.position,
            zone: c.zone,
            baseType: c.baseType,
            max: c.count,
          },
          asyncId,
          name: leg.unitName(asyncId),
          zoneLabel: c.zone === "space" ? undefined : (getPlanetData(c.zone)?.name ?? c.zone),
        };
      }),
  ];

  // Beside the hex, at constant screen size (the map container is scaled by the zoom); systems
  // on the right part of the map get the bar on their left so it stays on screen.
  const onLeft = tile.properties.x + TILE_WIDTH > contentSize.width * 0.7;
  const scale = 1 / (mapZoom > 0 ? mapZoom : 1);
  const style: CSSProperties = {
    left: onLeft ? tile.properties.x - 8 : tile.properties.x + TILE_WIDTH + 8,
    top: tile.properties.y + TILE_HEIGHT / 2,
    transform: `translate(${onLeft ? "-100%" : "0"}, -50%) scale(${scale})`,
    transformOrigin: onLeft ? "right center" : "left center",
  };
  const total = leg.shipCount + leg.cargoCount;
  // Empty cargo space while units that could fill it stay behind: point at them, never load them.
  const freeSlots = leg.shipCount > 0 ? Math.max(0, leg.cap.total - leg.cap.used) : 0;
  const isLoadable = ({ target, disabled }: Card) =>
    freeSlots > 0 &&
    target.kind === "cargo" &&
    !disabled &&
    leg.roomFor(target) > leg.pickedOf(target);
  const offerCargo = cards.some(isLoadable);
  const hint = route?.ionStormChoice && leg.stormMissing
    ? "Choose the Ion Storm wormhole in the tactical window."
    : (leg.problems[0] ?? (route && route.reason !== "" ? route.reason : null));

  return (
    <div className={styles.anchor} style={style}>
      {offerCargo && (
        <p className={styles.cargoStrip} role="status">
          <IconPackage size={16} aria-hidden="true" />
          {freeSlots} free cargo slot{freeSlots === 1 ? "" : "s"} - load fighters or ground forces?
        </p>
      )}
      <div
        ref={setBar}
        className={styles.bar}
        role="group"
        aria-label={`Pick units moving from ${draft.from}`}
        onContextMenu={(e) => e.preventDefault()}
      >
        {route === null && <span className={styles.loading}>Loading…</span>}
        {route !== null && cards.length === 0 && (
          <span className={styles.loading}>No units can move from here.</span>
        )}
        {cards.map((card) => (
          <UnitCard
            key={pickKey(card.target)}
            card={card}
            colorAlias={leg.colorAlias}
            faction={draft.faction}
            picked={leg.pickedOf(card.target)}
            max={card.disabled ? 0 : leg.roomFor(card.target)}
            loadable={isLoadable(card)}
            onChange={(delta) => leg.bump(card.target, delta)}
          />
        ))}
        {route !== null && cards.length > 0 && (
          <button
            type="button"
            className={buttonClass("primary", "md", styles.add)}
            disabled={!leg.canStage}
            onClick={leg.stage}
            title={hint ?? "Add these units to the flight plan - nothing moves until you fly it"}
          >
            <IconPlaylistAdd size={18} aria-hidden="true" />
            <span>
              {draft.legId ? "Update" : "Add"}
              {total > 0 ? ` ${total}` : ""}
              {offerCargo && leg.cargoCount === 0 ? ", no cargo" : ""}
            </span>
          </button>
        )}
        <button
          type="button"
          className={styles.close}
          aria-label="Close unit picker"
          onClick={closeMoveDraft}
        >
          <IconX size={16} />
        </button>
      </div>
      <DraftGalvanized unitName={leg.unitName} />
      {hint && total > 0 && (
        <p className={styles.hint} role="alert">
          {hint}
        </p>
      )}
    </div>
  );
}

function UnitCard({
  card,
  colorAlias,
  faction,
  picked,
  max,
  loadable,
  onChange,
}: {
  card: Card;
  colorAlias: string;
  faction: string;
  picked: number;
  max: number;
  /** Would fill free cargo space of the picked ships. */
  loadable: boolean;
  /** ``delta`` > 0 adds, < 0 removes; ``±Infinity`` = all / none. */
  onChange: (delta: number) => void;
}) {
  const label = `${card.name}${card.zoneLabel ? ` (${card.zoneLabel})` : ""}`;
  const disabled = card.disabled === true || (max <= 0 && picked === 0);
  const click = (event: MouseEvent) => {
    event.preventDefault();
    event.stopPropagation();
    if (disabled) return;
    if (event.shiftKey) onChange(Number.POSITIVE_INFINITY);
    // Wrapping counter: a click on a full stack clears it (same as the route chips).
    else onChange(max > 0 && picked >= max ? -picked : 1);
  };
  const rightClick = (event: MouseEvent) => {
    event.preventDefault();
    event.stopPropagation();
    if (!disabled) onChange(event.shiftKey ? Number.NEGATIVE_INFINITY : -1);
  };
  return (
    <div
      className={styles.card}
      data-picked={picked > 0 || undefined}
      data-loadable={loadable || undefined}
      data-disabled={disabled || undefined}
    >
      <button
        type="button"
        className={styles.cardMain}
        disabled={disabled}
        title={
          card.reason
            ? `${label}: ${card.reason}`
            : `${label}: click +1 (wraps to 0 when full), right-click −1, Shift = all`
        }
        aria-label={`${label}: ${picked} of ${max} selected`}
        onClick={click}
        onContextMenu={rightClick}
      >
        <span className={styles.sprite}>
          <Unit unitType={card.asyncId} colorAlias={colorAlias} faction={faction} scaleSprite />
        </span>
        {card.zoneLabel && <span className={styles.zone}>{card.zoneLabel}</span>}
        <span className={styles.count}>
          {picked}/{max}
        </span>
      </button>
      {picked > 0 && (
        <button
          type="button"
          className={styles.clear}
          aria-label={`Clear ${label}`}
          title="Clear"
          onClick={(e) => {
            e.stopPropagation();
            onChange(Number.NEGATIVE_INFINITY);
          }}
        >
          <IconX size={10} />
        </button>
      )}
    </div>
  );
}
