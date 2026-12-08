import { useState } from "react";
import { IconMinus, IconPlus, IconTarget, IconX } from "@tabler/icons-react";
import { useMapTargets } from "@/domains/strategy/mapPick";
import type { MapTargetKind } from "@/state/appStore";
import { lineKey, markKey, markOf, markedTotal, type AdjacentMark } from "./integratedEconomyMath";
import type { CartLine } from "./productionMath";
import type { ProductionBody } from "./useProduction";
import styles from "./ProductionOverlay.module.css";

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
  disabled = false,
}: {
  view: ProductionBody;
  cart: CartLine[];
  /** Marks of the current order (already trimmed by the window). */
  marks: AdjacentMark[];
  onChange: (marks: AdjacentMark[]) => void;
  systemName: (position: string) => string;
  planetName: (planet: string) => string;
  disabled?: boolean;
}) {
  const [editing, setEditing] = useState<Editing | null>(null);
  const allowance = view.integratedEconomy?.allowance ?? 0;
  const destinations = view.integratedEconomy?.destinations ?? [];
  const unitOf = (baseType: string) =>
    view.units.find((unit) => unit.baseType === baseType);
  const editingLine = editing ? cart.find((l) => lineKey(l) === editing.key) : undefined;
  const editingUnit = editingLine ? unitOf(editingLine.baseType) : undefined;
  const free = allowance - markedTotal(marks);

  /** One mark per cart line: replaces the line's previous destination. */
  const commit = (line: CartLine, position: string, planet: string | null) => {
    const others = marks.filter((mark) => markKey(mark) !== lineKey(line));
    const room = allowance - markedTotal(others);
    if (room <= 0) return;
    const count = Math.max(1, Math.min(line.count, room));
    onChange([
      ...others,
      { baseType: line.baseType, lineZone: line.zone, position, planet, count },
    ]);
  };

  const step = (mark: AdjacentMark, delta: number) => {
    const line = cart.find((l) => lineKey(l) === markKey(mark));
    if (!line) return;
    const others = marks.filter((m) => markKey(m) !== markKey(mark));
    const max = Math.min(line.count, allowance - markedTotal(others));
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
    editing && editing.position === null
      ? destinations
          .filter((d) =>
            editingUnit?.placement === "space" ? true : d.planets.length > 0,
          )
          .map((d) => d.position)
      : [];
  const planetTargets =
    editing && editing.position !== null && editingUnit?.placement === "planet"
      ? (destinations.find((d) => d.position === editing.position)?.planets ?? [])
      : [];
  useMapTargets(
    { systems: systemTargets, planets: planetTargets },
    onPick,
    { enabled: !disabled && (systemTargets.length > 0 || planetTargets.length > 0) },
  );

  // No Integrated Economy, no structures, not the home system, official game: the window is unchanged.
  if (allowance <= 0) return null;

  return (
    <div className={styles.ie} role="group" aria-label="Integrated Economy">
      <h4>Integrated Economy</h4>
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
        <div className={styles.ieRows}>
          {cart.map((line) => {
            const name = unitOf(line.baseType)?.name ?? line.baseType;
            const mark = markOf(marks, line);
            if (mark) {
              const line2 = cart.find((l) => lineKey(l) === markKey(mark));
              const room =
                allowance - markedTotal(marks.filter((m) => markKey(m) !== markKey(mark)));
              const capped =
                mark.count >= Math.min(line2?.count ?? mark.count, room);
              return (
                <span className={styles.ieChip} key={lineKey(line)}>
                  <b>{mark.count}×</b> {name}
                  <small>
                    → {systemName(mark.position)}
                    {mark.planet ? ` · ${planetName(mark.planet)}` : " · space"}
                  </small>
                  <button
                    type="button"
                    aria-label={`Send one fewer ${name} next door`}
                    disabled={disabled || mark.count <= 1}
                    onClick={() => step(mark, -1)}
                  >
                    <IconMinus size={12} aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    aria-label={`Send one more ${name} next door`}
                    disabled={disabled || capped}
                    onClick={() => step(mark, 1)}
                  >
                    <IconPlus size={12} aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    aria-label={`Return ${name} to ${systemName(view.position)}`}
                    disabled={disabled}
                    onClick={() =>
                      onChange(marks.filter((m) => markKey(m) !== markKey(mark)))
                    }
                  >
                    <IconX size={12} aria-hidden="true" />
                  </button>
                </span>
              );
            }
            const canSend =
              unitOf(line.baseType)?.placement === "space"
                ? destinations.length > 0
                : destinations.some((d) => d.planets.length > 0);
            const title = !canSend
              ? `No adjacent system where ${name} may be placed (a ground force needs a planet you control there)`
              : free <= 0
                ? `Already sending ${allowance} unit(s) next door`
                : `Send ${name} to an adjacent system picked on the map`;
            return (
              <span className={styles.ieLine} key={lineKey(line)}>
                <button
                  type="button"
                  className={styles.ieSend}
                  disabled={disabled || free <= 0 || !canSend}
                  title={title}
                  onClick={() => setEditing({ key: lineKey(line), position: null })}
                >
                  <IconTarget size={14} aria-hidden="true" /> Send {line.count}× {name} next door
                </button>
                {editing?.key === lineKey(line) && (
                  <small className={styles.why}>
                    Click a highlighted {editing.position === null ? "system" : "planet you control there"} on the map.
                  </small>
                )}
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}
