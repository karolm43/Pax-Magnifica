import { Unit } from "@/shared/ui/Unit";
import { Token } from "./Token";
import { Attachment } from "./Attachment";
import { EntityStack } from "@/entities/positioning";
import { getUnitZIndex } from "@/utils/zIndexLayers";
import { UnitBadge } from "./UnitBadge";
import { getTextColor } from "@/entities/lookup/colors";
import type { LawInPlay } from "@/entities/data/types";
import { isBadgeUnit } from "./UnitStack/unitType";
import {
  calculateUnitArrangement,
  getRenderedStackFootprint,
} from "@/entities/geometry/renderedStackGeometry";
import { useDelayedHover } from "./UnitStack/useDelayedHover";
import { useDecalPaths } from "./UnitStack/useDecalPaths";
import { getGenericUnitDataByAsyncId } from "@/entities/lookup/units";
import { useMapFlightAnimation } from "./UnitStack/useMapFlightAnimation";
import { GalvanizeBadge } from "./UnitStack/GalvanizeBadge";
import { LooseCargo } from "./UnitStack/LooseCargo";
import { FlightEngines } from "./UnitStack/FlightEngines";
import { useFactionUnit } from "@/shared/ui/Unit/useFactionUnit";
import { crystalFighterLevel, dockLookOf, superDreadnoughtLevel } from "@/shared/ui/Unit/factionUnit";
import { DockThrusters } from "./UnitStack/DockThrusters";
import type { DockLookKey } from "@/entities/replay/dockForges";
import {
  flightOptions,
  isVisibleFlight,
  transitionClassName,
  transitionDelayStyle,
  unitSlots,
} from "./UnitStack/transition";
import type { MapUnitTransition, StateCounts } from "@/entities/replay/types";
import { stateCount, stackHolder, unitStates } from "@/entities/replay/unitState";
import { travelsByGate } from "@/entities/replay/flightPath";
import { useUnitDrag } from "./hooks/useUnitDrag";
import { UnitDragGhost } from "./UnitDragGhost";
import { useAppStore } from "@/state/appStore";
import { useUnitHand } from "../unitHandStore";
import classes from "./UnitStack.module.css";

const EMPTY_STATES: StateCounts = [0, 0, 0, 0];

type UnitStackProps = {
  stack: EntityStack;
  stackKey: string;
  colorAlias: string;
  onUnitMouseOver?: (stackKey: string, event: React.MouseEvent) => void;
  onUnitMouseLeave?: (stackKey: string, event: React.MouseEvent) => void;
  onUnitSelect?: (stackKey: string, event: React.MouseEvent) => void;
  onUnitClick?: (stackKey: string, event: React.MouseEvent) => void;
  lawsInPlay?: LawInPlay[];
  mapTransition?: MapUnitTransition;
  replayHidden?: boolean;
  layoutUnitStates?: StateCounts;
  layoutStateOffsets?: StateCounts;
  damageAtMs?: number;
  delayedDamageStates?: StateCounts;
  /** Pozycja kafelka (RPP) — włącza drag-and-drop przenoszenia jednostek. */
  tilePosition?: string;
  /** Żeton-planeta wyczerpana (Avernus) - szary sprite. */
  exhausted?: boolean;
  /**
   * U1 faction dock (T-0143) that produced this `added` stack (`ffac:1`, `tear:2`, ...): the new
   * units appear in that dock's own way (`planDockForges`, UnitStack.module.css).
   */
  dockForge?: DockLookKey | null;
};

export function UnitStack({
  stackKey,
  stack,
  colorAlias,
  onUnitMouseOver,
  onUnitMouseLeave,
  onUnitSelect,
  onUnitClick,
  lawsInPlay,
  mapTransition,
  replayHidden = false,
  layoutUnitStates,
  layoutStateOffsets,
  damageAtMs,
  delayedDamageStates,
  tilePosition,
  exhausted = false,
  dockForge = null,
}: UnitStackProps) {
  const { entityId: unitType, faction, count, x, y, entityType } = stack;
  const isBadge = isBadgeUnit(unitType);

  /* Drag-and-drop przenoszenia (God-Mode). Aktywny tylko dla realnych jednostek
     z pozycją kafelka i poza replayem (``mapTransition``) — żetony/attachmenty i
     odtwarzanie historii nie są przenoszone gestem. Hook podpina natywne listenery
     startu gestu (``dragRef``) blokujące pan mapy; patrz useUnitDrag. */
  const dndEnabled = entityType === "unit" && !!tilePosition && !mapTransition;
  const unitDrag = useUnitDrag(
    dndEnabled
      ? {
          fromPosition: tilePosition,
          fromZone: stackHolder(stack),
          faction,
          asyncId: unitType,
          count,
        }
      : null,
  );
  // Łączy ref animacji lotu (flightRef) z refem DnD (dragRef) na jednym wrapperze.
  const setWrapperRef = (node: HTMLDivElement | null) => {
    (flightRef as React.MutableRefObject<HTMLDivElement | null>).current = node;
    if (dndEnabled) unitDrag.dragRef(node);
  };
  const dragProps = dndEnabled
    ? {
        onClickCapture: unitDrag.onClickCapture,
        onContextMenuCapture: unitDrag.onContextMenuCapture,
      }
    : {};
  /* Oznaczenie stosu STATKU w DOM — pozwala drop-detekcji (``elementFromPoint``)
     rozpoznać „upuszczono ładunek NA ten statek" i otworzyć okno załadunku. Niesie
     asyncId/frakcję/pozycję; capacity rozstrzyga logika dragu (useUnitDrag). */
  const shipTag =
    entityType === "unit" && tilePosition
      ? {
          "data-ship-async": unitType,
          "data-ship-faction": faction,
          "data-ship-pos": tilePosition,
          "data-ship-zone": stackHolder(stack),
          "data-ship-count": count,
        }
      : {};
  // Czy ten statek jest aktualnym celem załadunku (kursor z ładunkiem nad nim) —
  // wtedy go podświetlamy, by było jasne „tu włożysz jednostkę".
  // Zaznaczenie Ctrl+klik: ile sztuk TEGO stosu jest w grupie do wspólnego ruchu.
  const selectedCount = useAppStore((s) =>
    dndEnabled &&
    s.multiSelect?.fromPosition === tilePosition &&
    s.multiSelect.faction === faction
      ? (s.multiSelect.items[`${unitType}|${stackHolder(stack)}`]?.count ?? 0)
      : 0,
  );
  // Units of this stack are in the player's hand: what stays on the map is dimmed.
  const inHand = useUnitHand(
    ({ hand }) =>
      dndEnabled &&
      hand !== null &&
      hand.selection.fromPosition === tilePosition &&
      hand.selection.faction === faction &&
      `${unitType}|${stackHolder(stack)}` in hand.selection.items,
  );
  const selectedBadge =
    selectedCount > 0 ? (
      <span className={classes.selectedBadge}>
        {selectedCount}/{count}
      </span>
    ) : null;
  const dragLoadTarget = useAppStore((s) => s.dragLoadTarget);
  const isLoadTarget =
    !!tilePosition &&
    dragLoadTarget?.position === tilePosition &&
    dragLoadTarget?.asyncId === unitType;
  /* Combat badges are compact summaries and must stay legible above the much
     larger rotated ship silhouettes in the transition layer. Cargo boarding or leaving a
     carrier stays BELOW the ships: it slips under the hull, so it reads as going inside. */
  const baseZIndex =
    getUnitZIndex(unitType, 0) +
    (mapTransition && isBadge && !mapTransition.cargoRide ? 200 : 0);
  // Ships turn along their course. War suns (gates) and everything riding a carrier stay upright.
  const rotateInFlight =
    !isBadge &&
    !travelsByGate(unitType) &&
    getGenericUnitDataByAsyncId(unitType)?.isShip === true;
  const enginesLit = rotateInFlight && isVisibleFlight(mapTransition);
  // Faction unit + version of this stack (rule U1, T-0138): its own flight engines.
  const factionUnit = useFactionUnit(unitType, faction);
  // Floating Factory (Saar, T-0143): a dock that moves "as if it were a ship" - upright art,
  // its own thrusters on the rim that trails the course (`DockThrusters`).
  const dockLook = dockLookOf(factionUnit);
  const dockFlying = !!dockLook?.startsWith("ffac") && isVisibleFlight(mapTransition);
  const flightRef = useMapFlightAnimation(
    flightOptions(mapTransition, x, y, rotateInFlight),
  );
  const isUnit = entityType === "unit";
  const clickableClass = isUnit && onUnitClick ? classes.clickable : "";
  const wrapperClass = `${transitionClassName(mapTransition)} ${replayHidden ? classes.mapReplayHidden : ""} ${clickableClass}`;
  const delayStyle = transitionDelayStyle(mapTransition);
  const { handleMouseEnter, handleMouseLeave } = useDelayedHover(
    stackKey,
    onUnitMouseOver,
    onUnitMouseLeave,
  );
  const { bgDecalPath, decalPath } = useDecalPaths(
    unitType,
    faction,
    colorAlias,
  );

  const states = unitStates(stack);
  const galvanizedCount = states[2] + states[3];
  const handlers = {
    "data-map-object": "", // jednostka: nad nią nie pokazujemy dymku systemu
    onMouseEnter: isUnit && onUnitMouseOver ? handleMouseEnter : undefined,
    onMouseLeave: isUnit && onUnitMouseLeave ? handleMouseLeave : undefined,
    onMouseDown:
      isUnit && onUnitSelect
        ? (e: React.MouseEvent) => onUnitSelect(stackKey, e)
        : undefined,
    onClick:
      isUnit && onUnitClick
        ? (e: React.MouseEvent) => onUnitClick(stackKey, e)
        : undefined,
  };

  if (isBadge) {
    // Hybrid Crystal Fighter II (Naalu, T-0146): only the II may fly on its own (hcf2 "This unit may
    // move without being transported" - `assets/data/units/pok.json`, `naalu_fighter2`), so only the II
    // draws a thin crystal-green trail along its course. Fighters are a badge on the map, so the trail
    // hangs on the badge.
    const hcf = crystalFighterLevel(factionUnit);
    const crystalTrail = hcf === 2 && isVisibleFlight(mapTransition) && mapTransition;
    const badgeFootprint = getRenderedStackFootprint({
      entityId: unitType,
      entityType,
      count,
    });

    return (
      <div
        ref={setWrapperRef}
        className={`${classes.badgeContainer} ${wrapperClass} ${dndEnabled ? classes.draggable : ""} ${isLoadTarget ? classes.loadTarget : ""} ${selectedCount > 0 ? classes.multiSelected : ""} ${inHand ? classes.inHand : ""}`}
        style={{
          left: `${x}px`,
          top: `${y}px`,
          zIndex: baseZIndex,
          ...delayStyle,
        }}
        {...handlers}
        {...dragProps}
        {...shipTag}
        data-faction-unit={factionUnit ? `${factionUnit.unitId}:${factionUnit.level}` : undefined}
        data-dock-forge={(mapTransition?.kind === "added" && dockForge) || undefined}
      >
        <UnitDragGhost ghost={unitDrag.ghost} faction={faction} colorAlias={colorAlias} />
        {selectedBadge}
        {crystalTrail && (
          <span
            className={classes.crystalTrail}
            data-hcf-trail={hcf}
            aria-hidden="true"
            style={
              {
                // Behind the group: opposite to its course.
                "--trail": `${(Math.atan2(crystalTrail.toY - y, crystalTrail.toX - x) * 180) / Math.PI + 180}deg`,
              } as React.CSSProperties
            }
          />
        )}
        <div
          className={classes.badgeInnerWrapper}
          style={{
            width: `${badgeFootprint.width}px`,
            height: `${badgeFootprint.height}px`,
          }}
        >
          {mapTransition?.cargoRide ? (
            <LooseCargo unitId={unitType} count={count} colorAlias={colorAlias} />
          ) : (
            <UnitBadge
              unitType={unitType}
              colorAlias={colorAlias}
              faction={faction}
              count={count}
              textColor={getTextColor(colorAlias)}
            />
          )}
          {galvanizedCount > 0 && (
            <GalvanizeBadge
              count={galvanizedCount}
              style={{ top: "5%", left: "100%", zIndex: baseZIndex + 100 }}
            />
          )}
        </div>
      </div>
    );
  }

  const transitionLayout = mapTransition?.layoutUnitStates ?? layoutUnitStates;
  const layoutStates = transitionLayout ?? states;
  const layoutCount = stateCount(layoutStates);
  const showIndividualGalvanized = galvanizedCount === 1 || unitType === "mf";
  const slots = unitSlots({
    states,
    layoutStates,
    layoutOffsets:
      mapTransition?.layoutStateOffsets ?? layoutStateOffsets ?? EMPTY_STATES,
    delayedDamage:
      mapTransition?.delayedDamageStates ?? delayedDamageStates ?? EMPTY_STATES,
    showIndividualGalvanized,
  });
  const damageDelayMs = mapTransition?.damageAtMs ?? damageAtMs;
  const footprint = getRenderedStackFootprint({
    entityId: unitType,
    entityType,
    count: layoutCount,
  });

  return (
    <div
      ref={setWrapperRef}
      {...handlers}
      {...dragProps}
      {...shipTag}
      data-sdn={superDreadnoughtLevel(factionUnit) ?? undefined}
      data-faction-unit={factionUnit ? `${factionUnit.unitId}:${factionUnit.level}` : undefined}
      data-dock-forge={(mapTransition?.kind === "added" && dockForge) || undefined}
      className={`${classes.stackWrapper} ${wrapperClass} ${dndEnabled ? classes.draggable : ""} ${isLoadTarget ? classes.loadTarget : ""} ${selectedCount > 0 ? classes.multiSelected : ""} ${inHand ? classes.inHand : ""}`}
      style={{
        left: `${x + (footprint.left + footprint.right) / 2}px`,
        top: `${y + (footprint.top + footprint.bottom) / 2}px`,
        width: `${footprint.width}px`,
        height: `${footprint.height}px`,
        zIndex: baseZIndex,
        // Stos żetonu/załącznika (np. Custodians na Mecatol Rex) nie łapie klików
        // całym prostokątem - klik ma dojść do heksa (zaznaczenie / aktywacja systemu).
        // Sam żeton z opisem reguły ma własną ramkę (hover) w Token.tsx.
        ...(isUnit ? {} : { pointerEvents: "none" as const }),
        ...delayStyle,
      }}
    >
      <UnitDragGhost ghost={unitDrag.ghost} faction={faction} colorAlias={colorAlias} />
      {selectedBadge}
      {galvanizedCount > 1 && !showIndividualGalvanized && (
        <GalvanizeBadge
          count={galvanizedCount}
          className={classes.galvanizeBadgeContainer}
          style={{ left: "50%", top: "45%", zIndex: baseZIndex + 100 }}
        />
      )}

      {slots.map((slot) => {
        const { stackOffsetX, stackOffsetY, zIndexOffset } =
          calculateUnitArrangement(
            unitType,
            entityType,
            slot.index,
            layoutCount,
          );
        const unitKey = `${stackKey}-${slot.index}`;
        const xPos = stackOffsetX - footprint.left;
        const yPos = stackOffsetY - footprint.top;

        if (entityType === "token") {
          return (
            <Token
              key={unitKey}
              tokenId={unitType}
              faction={faction}
              tilePosition={tilePosition}
              exhausted={exhausted}
              x={xPos}
              y={yPos}
              zIndex={baseZIndex + zIndexOffset}
            />
          );
        }
        if (entityType === "attachment") {
          return (
            <Attachment
              key={unitKey}
              unitType={unitType}
              faction={faction}
              x={xPos}
              y={yPos}
              zIndex={baseZIndex}
            />
          );
        }
        const unit = (
          <Unit
            key={unitKey}
            unitType={unitType}
            colorAlias={colorAlias}
            faction={faction}
            bgDecalPath={bgDecalPath}
            decalPath={decalPath || undefined}
            lawsInPlay={lawsInPlay}
            galvanized={slot.galvanized}
            sustained={slot.sustained}
            damageMarkerDelayMs={slot.delayDamage ? damageDelayMs : undefined}
            x={xPos}
            y={yPos}
            zIndex={baseZIndex + zIndexOffset}
          />
        );
        if (dockFlying && mapTransition) {
          return [
            <DockThrusters
              key={`${unitKey}-thrusters`}
              colorAlias={colorAlias}
              x={xPos}
              y={yPos}
              zIndex={baseZIndex + zIndexOffset - 1}
              courseDeg={
                (Math.atan2(mapTransition.toY - y, mapTransition.toX - x) * 180) / Math.PI
              }
              throttled={!!mapTransition.flightPath}
              factionUnit={factionUnit}
            />,
            unit,
          ];
        }
        if (!enginesLit) return unit;
        return [
          <FlightEngines
            key={`${unitKey}-engines`}
            unitType={unitType}
            colorAlias={colorAlias}
            x={xPos}
            y={yPos}
            zIndex={baseZIndex + zIndexOffset - 1}
            throttled={!!mapTransition?.flightPath}
            deflectors={
              mapTransition?.flightPath?.some((leg) => leg.anomaly === "asteroid") ?? false
            }
            gravityDrive={mapTransition?.gravityDrive ?? false}
            factionUnit={factionUnit}
          />,
          unit,
        ];
      })}
    </div>
  );
}
