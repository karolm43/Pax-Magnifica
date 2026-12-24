import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  IconArrowRight,
  IconMapPin,
  IconMinus,
  IconPlus,
  IconTarget,
  IconX,
} from "@tabler/icons-react";
import { useMapTargets } from "@/domains/strategy/mapPick";
import { buttonClass } from "@/ds";
import { PaxSeal } from "@/shared/ui/PaxCardMark";
import { usePillTray } from "@/shared/ui/PillTray";
import { Unit } from "@/shared/ui/Unit";
import type { MapTargetKind } from "@/state/appStore";
import { lineKey, markKey, markOf, markedTotal, type AdjacentMark } from "./integratedEconomyMath";
import type { CartLine } from "./productionMath";
import type { ProductionBody } from "./useProduction";
import styles from "./ProductionPanelBody.module.css";

/*
 * PAX Integrated Economy (R67 §67.8) in the production window: a player producing in their home
 * system may send some of the produced units to adjacent systems that contain their units. The
 * backend already tells the window how many (`allowance = floor(structures / 2)`) and where
 * (`destinations`); this section only marks which cart lines go next door, and the systems (and,
 * for a ground force, the controlled planets) are picked ON THE MAP (AGENTS.md map-pick rule).
 * The engine validates again: a ship cannot enter a blockaded system, a ground force needs a
 * planet the player controls there (⚠️ ASSUMPTION, docs/rules_pax/C_technology.md).
 */

/** The cart line whose destination is being picked now; `position` null = still picking the system. */
type Editing = { key: string; position: string | null };

export function IntegratedEconomySection({
  view,
  cart,
  marks,
  onChange,
  systemName,
  planetName,
  colorAlias = "gry",
  disabled = false,
  onMapPick,
}: {
  view: ProductionBody;
  cart: CartLine[];
  /** Marks of the current order (already trimmed by the window). */
  marks: AdjacentMark[];
  onChange: (marks: AdjacentMark[]) => void;
  systemName: (position: string) => string;
  planetName: (planet: string) => string;
  /** The producing player's unit colour, so the row shows the same unit chip as the cards. */
  colorAlias?: string;
  disabled?: boolean;
  /** The production scene covers the map: it steps aside while a destination is picked there. */
  onMapPick?: (picking: boolean) => void;
}) {
  const [editing, setEditing] = useState<Editing | null>(null);
  const allowance = view.integratedEconomy?.allowance ?? 0;
  // Units an earlier produce order of this PRODUCTION use already sent next door (T-0231): the
  // allowance is per use, not per call, so they are gone from this order's room.
  const placed = view.integratedEconomy?.placed ?? 0;
  const destinations = view.integratedEconomy?.destinations ?? [];
  const unitOf = (baseType: string) =>
    view.units.find((unit) => unit.baseType === baseType);
  const editingLine = editing ? cart.find((l) => lineKey(l) === editing.key) : undefined;
  const editingUnit = editingLine ? unitOf(editingLine.baseType) : undefined;
  /** Room left for THIS order: earlier sends of the same PRODUCTION use are already spent. */
  const room = Math.max(0, allowance - placed);
  const free = room - markedTotal(marks);

  /** One mark per cart line: replaces the line's previous destination. */
  const commit = (line: CartLine, position: string, planet: string | null) => {
    const others = marks.filter((mark) => markKey(mark) !== lineKey(line));
    const left = room - markedTotal(others);
    if (left <= 0) return;
    const count = Math.max(1, Math.min(line.count, left));
    onChange([
      ...others,
      { baseType: line.baseType, lineZone: line.zone, position, planet, count },
    ]);
  };

  const step = (mark: AdjacentMark, delta: number) => {
    const line = cart.find((l) => lineKey(l) === markKey(mark));
    if (!line) return;
    const others = marks.filter((m) => markKey(m) !== markKey(mark));
    const max = Math.min(line.count, room - markedTotal(others));
    const count = Math.min(max, Math.max(1, mark.count + delta));
    onChange([...others, { ...mark, count }]);
  };

  const onPick = (target: string, kind: MapTargetKind) => {
    if (!editing || !editingLine || disabled) return;
    if (kind === "system") {
      // A ship goes straight to the space area of the system; a ground force still needs a planet.
      if (editingUnit?.placement === "space") {
        commit(editingLine, target, null);
        setEditing(null);
      } else {
        setEditing({ ...editing, position: target });
      }
      return;
    }
    if (editing.position === null) return;
    commit(editingLine, editing.position, target);
    setEditing(null);
  };

  const systemTargets =
    editing && free > 0 && editing.position === null
      ? destinations
          .filter((d) =>
            editingUnit?.placement === "space" ? true : d.planets.length > 0,
          )
          .map((d) => d.position)
      : [];
  const planetTargets =
    editing && free > 0 && editing.position !== null && editingUnit?.placement === "planet"
      ? (destinations.find((d) => d.position === editing.position)?.planets ?? [])
      : [];
  useMapTargets(
    { systems: systemTargets, planets: planetTargets },
    onPick,
    { enabled: !disabled && (systemTargets.length > 0 || planetTargets.length > 0) },
  );

  // A full allowance ends the pick: the map must not keep offering destinations the engine refuses.
  useEffect(() => {
    if (free <= 0) setEditing(null);
  }, [free]);

  const picking = editing !== null;
  const pickRef = useRef(onMapPick);
  pickRef.current = onMapPick;
  useEffect(() => {
    if (!picking) return;
    pickRef.current?.(true);
    return () => pickRef.current?.(false);
  }, [picking]);
  const tray = usePillTray(picking && onMapPick !== undefined);

  // No Integrated Economy, no structures, not the home system, official game: the window is unchanged.
  if (allowance <= 0) return null;

  // The meter counts the whole PRODUCTION use: units an earlier order sent + this order's marks.
  const sent = Math.min(allowance, placed + markedTotal(marks));
  const left = Math.max(0, allowance - sent);
  const home = systemName(view.position);
  const sprite = (baseType: string) => {
    const asyncId = unitOf(baseType)?.asyncId;
    return (
      <span className={styles.ieSprite} aria-hidden="true">
        {asyncId ? (
          <Unit
            unitType={asyncId}
            colorAlias={colorAlias}
            faction={view.faction ?? undefined}
            scaleSprite
          />
        ) : null}
      </span>
    );
  };

  // T-0218: a calm allowance meter in the window's slot language ("N of M" + one pip per unit),
  // then one row per cart line: the unit chip, where it goes, and its controls on the right.
  // Only the marked row settles in once (opacity/rise, no overshoot); nothing pulses while the
  // map waits for a click (docs/ANIMATIONS.md tone rule).
  return (
    <div className={styles.ie} role="group" aria-label="Integrated Economy">
      {/* The scene is aside now, and this row with it: the request stands over the map. */}
      {tray && picking && createPortal(
        <div className={styles.iePick}>
          <span role="status">
            Click a highlighted {editing?.position === null ? "system" : "planet"} for {editingUnit?.name ?? "the unit"}
          </span>
          <button type="button" className={buttonClass("default", "sm")} onClick={() => setEditing(null)}>
            Cancel
          </button>
        </div>,
        tray,
      )}
      <div className={styles.ieHead}>
        <h4>
          <PaxSeal label="PAX technology" className={styles.ieSeal} />
          Integrated Economy
        </h4>
        <span
          className={styles.ieMeter}
          role="status"
          aria-label={`${sent} of ${allowance} sent next door, ${left} left`}
          data-full={left === 0 || undefined}
        >
          <span className={styles.iePips} aria-hidden="true">
            {Array.from({ length: allowance }, (_, i) => (
              <span key={i} data-on={i < sent || undefined} />
            ))}
          </span>
          <b>{sent}</b>
          <span>of {allowance}</span>
          <small>{left === 0 ? "all sent" : `${left} left`}</small>
        </span>
      </div>
      <p className={styles.ieLead}>
        Integrated Economy: up to <b>{allowance}</b> units may go to adjacent systems.
      </p>
      {destinations.length === 0 ? (
        <span className={styles.empty}>
          No adjacent system contains your units - nothing can go next door.
        </span>
      ) : cart.length === 0 ? (
        <span className={styles.empty}>
          Add units to the order, then mark which ones go next door.
        </span>
      ) : (
        <ul className={styles.ieRows}>
          {cart.map((line) => {
            const name = unitOf(line.baseType)?.name ?? line.baseType;
            const mark = markOf(marks, line);
            if (mark) {
              const roomLeft =
                room - markedTotal(marks.filter((m) => markKey(m) !== markKey(mark)));
              const capped = mark.count >= Math.min(line.count, roomLeft);
              return (
                <li className={styles.ieRow} data-state="marked" key={lineKey(line)}>
                  {sprite(line.baseType)}
                  <span className={styles.ieText}>
                    <span className={styles.ieName}>
                      <b>{mark.count}×</b> {name}
                      {mark.count < line.count ? (
                        <small>
                          {" "}
                          · {line.count - mark.count} stay{line.count - mark.count === 1 ? "s" : ""} home
                        </small>
                      ) : null}
                    </span>
                    <span className={styles.ieDest}>
                      <IconArrowRight size={13} aria-hidden="true" /> {systemName(mark.position)}
                      {mark.planet ? ` · ${planetName(mark.planet)}` : " · space"}
                    </span>
                  </span>
                  <span className={styles.ieCtrls}>
                    <button
                      type="button"
                      aria-label={`Send one fewer ${name} next door`}
                      disabled={disabled || mark.count <= 1}
                      onClick={() => step(mark, -1)}
                    >
                      <IconMinus size={13} aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      aria-label={`Send one more ${name} next door`}
                      title={capped && mark.count < line.count ? "No Integrated Economy room left" : undefined}
                      disabled={disabled || capped}
                      onClick={() => step(mark, 1)}
                    >
                      <IconPlus size={13} aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      className={styles.ieReturn}
                      aria-label={`Return ${name} to ${home}`}
                      title={`Keep ${name} in ${home}`}
                      disabled={disabled}
                      onClick={() =>
                        onChange(marks.filter((m) => markKey(m) !== markKey(mark)))
                      }
                    >
                      <IconX size={13} aria-hidden="true" />
                    </button>
                  </span>
                </li>
              );
            }
            const ground = unitOf(line.baseType)?.placement !== "space";
            const hasTarget = ground
              ? destinations.some((d) => d.planets.length > 0)
              : destinations.length > 0;
            // The allowance is spent for this order: no new adjacent line may start (T-0228).
            const canSend = hasTarget && left > 0;
            const picking = editing?.key === lineKey(line);
            const title = !hasTarget
              ? `No adjacent system where ${name} may be placed (a ground force needs a planet you control there)`
              : left <= 0
                ? `Already sending ${allowance} unit(s) next door`
                : `Send ${name} to an adjacent system picked on the map`;
            return (
              <li
                className={styles.ieRow}
                data-state={picking ? "picking" : canSend ? "idle" : "blocked"}
                key={lineKey(line)}
              >
                {sprite(line.baseType)}
                <span className={styles.ieText}>
                  <span className={styles.ieName}>
                    <b>{line.count}×</b> {name}
                  </span>
                  {picking ? (
                    <small className={styles.ieHint} role="status">
                      <IconMapPin size={13} aria-hidden="true" /> Click a highlighted{" "}
                      {editing?.position === null ? "system" : "planet you control there"} on the map.
                    </small>
                  ) : !hasTarget ? (
                    <small className={styles.ieMuted}>No adjacent planet of yours to land on</small>
                  ) : left <= 0 ? (
                    <small className={styles.ieMuted}>
                      All {allowance} unit(s) already sent next door
                    </small>
                  ) : (
                    <small className={styles.ieMuted}>stays in {home}</small>
                  )}
                </span>
                <span className={styles.ieCtrls}>
                  {picking ? (
                    <button
                      type="button"
                      className={styles.ieCancel}
                      aria-label={`Stop choosing a destination for ${name}`}
                      onClick={() => setEditing(null)}
                    >
                      Cancel
                    </button>
                  ) : (
                    <button
                      type="button"
                      className={styles.ieSend}
                      aria-label={`Send ${line.count}× ${name} next door`}
                      disabled={disabled || !canSend}
                      title={title}
                      onClick={() => setEditing({ key: lineKey(line), position: null })}
                    >
                      <IconTarget size={14} aria-hidden="true" /> Send next door
                    </button>
                  )}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
