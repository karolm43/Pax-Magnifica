import { IconArrowRight, IconPencil, IconRocket, IconTrash } from "@tabler/icons-react";
import { useAppStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import { getColorAlias } from "@/entities/lookup/colors";
import { getTileById } from "@/entities/lookup/systems";
import { lookupUnit } from "@/entities/lookup/units";
import { Unit } from "@/shared/ui/Unit";
import { BOOST_NAMES, neededBoosts, type StagedLeg } from "./flightPlan";
import { asyncOfBase, draftCapacity } from "./routeTypes";
import styles from "./FlightPlanList.module.css";

/**
 * Staged legs of the flight plan (RULES.md 32.4): where each group flies from, which ships and
 * cargo, free cargo space, which one-ship bonus it spends, and Edit / Remove. The routes are
 * drawn on the map (``FlightPlanLayer``); a click on the row or on the leg's source system on the
 * map reopens it, for example to load the free space.
 */
export function FlightPlanList({ legs }: { legs: StagedLeg[] }) {
  const gameData = useGameData();
  const editStagedLeg = useAppStore((s) => s.editStagedLeg);
  const removeStagedLeg = useAppStore((s) => s.removeStagedLeg);
  const editing = useAppStore((s) => s.moveDraft?.legId);
  const flyingLegs = useAppStore((s) => s.flyingLegs);
  const gravityDrive = useAppStore((s) => s.gravityDrive);
  const tempesta = useAppStore((s) => s.tempesta);
  const imperator = useAppStore((s) => s.imperator);
  if (legs.length === 0) return null;

  const systemName = (position: string) => {
    const tile = gameData?.tiles?.[position];
    const name = tile ? getTileById(tile.systemId)?.name : undefined;
    return name ? `${position} · ${name}` : position;
  };

  return (
    <ol className={styles.list} aria-label="Flight plan">
      {legs.map((leg, index) => {
        const player = gameData?.playerData?.find((p) => p.faction === leg.faction);
        const colorAlias = getColorAlias(player?.color);
        const picks = Object.values(leg.picks).filter((p) => p.count > 0);
        const boosts = neededBoosts(leg.route, leg.picks, { gravityDrive, tempesta, imperator });
        const jumps = (leg.route.route?.length ?? 1) - 1;
        const cap = draftCapacity(leg);
        // Sent and not answered yet: there is nothing to edit or remove.
        const flying = flyingLegs.some((l) => l.id === leg.id);
        const free = flying ? 0 : Math.max(0, cap.total - cap.used);
        return (
          <li
            key={leg.id}
            className={styles.leg}
            data-editing={leg.id === editing || undefined}
            data-flying={flying || undefined}
            // The Edit button is the keyboard way to the same thing.
            onClick={flying ? undefined : () => editStagedLeg(leg.id)}
          >
            <header className={styles.head}>
              <span className={styles.index}>{index + 1}</span>
              <span className={styles.from}>
                <IconRocket size={12} aria-hidden="true" /> {systemName(leg.from)}
                <IconArrowRight size={11} aria-hidden="true" />
                <small>
                  {jumps} jump{jumps === 1 ? "" : "s"}
                </small>
              </span>
              {leg.id !== "open" && !flying && (
                <span className={styles.tools}>
                  <button
                    type="button"
                    className={styles.tool}
                    aria-label={`Edit the leg from ${systemName(leg.from)}`}
                    onClick={() => editStagedLeg(leg.id)}
                  >
                    <IconPencil size={13} />
                  </button>
                  <button
                    type="button"
                    className={styles.tool}
                    aria-label={`Remove the leg from ${systemName(leg.from)}`}
                    onClick={(event) => {
                      event.stopPropagation();
                      removeStagedLeg(leg.id);
                    }}
                  >
                    <IconTrash size={13} />
                  </button>
                </span>
              )}
            </header>
            <div className={styles.units}>
              {picks.map((p) => {
                const asyncId = asyncOfBase(p.baseType);
                const name = lookupUnit(asyncId, leg.faction, player)?.name ?? p.baseType;
                return (
                  <span
                    key={`${p.kind}|${p.position}|${p.zone}|${p.baseType}`}
                    className={styles.unit}
                    data-cargo={p.kind === "cargo" || undefined}
                    title={p.kind === "cargo" ? `${name} (carried)` : name}
                  >
                    <span className={styles.sprite}>
                      <Unit
                        unitType={asyncId}
                        colorAlias={colorAlias}
                        faction={leg.faction}
                        scaleSprite
                      />
                    </span>
                    <b>{p.count}</b>
                  </span>
                );
              })}
            </div>
            {free > 0 && (
              <small className={styles.free}>
                {free} free cargo slot{free === 1 ? "" : "s"} - click to load
              </small>
            )}
            {boosts.length > 0 && (
              <div className={styles.boosts}>
                {boosts.map((b) => (
                  <span key={b} className={styles.boost} title="+1 move for one ship of this leg">
                    {BOOST_NAMES[b]} +1
                  </span>
                ))}
              </div>
            )}
          </li>
        );
      })}
    </ol>
  );
}
