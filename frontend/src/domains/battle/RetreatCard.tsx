import { useState } from "react";
import { IconArrowBackUp } from "@tabler/icons-react";
import type { RetreatLoad, RetreatOption } from "@/api/boardQueries";
import { BASE_TYPE_BY_ASYNC } from "@/domains/map/components/UnitStack/cargo";
import { lookupUnit } from "@/entities/lookup/units";
import { baseTypeOf, mergeGalvanized, splitGalvanized } from "@/entities/units/galvanized";
import { Stepper } from "@/shared/ui/Stepper/Stepper";
import { Unit } from "@/shared/ui/Unit";
import { cargoKey, fighterCargo, initialPicks, loadProblem, loadUsed } from "./retreatLoad";
import { buttonClass } from "@/ds";
import styles from "./BattleOverlay.module.css";

const ASYNC_BY_BASE: Record<string, string> = Object.fromEntries(
  Object.entries(BASE_TYPE_BY_ASYNC).map(([asyncId, base]) => [base, asyncId]),
);
const POOL_LABEL: Record<string, string> = {
  // "Auto" = tactic, then fleet, then strategy (engine order, `retreat.AUTO_POOL`).
  auto: "Auto (tactic, then fleet, then strategy)",
  tactic: "Tactic pool",
  fleet: "Fleet pool",
  strategy: "Strategy pool",
};

export type RetreatCargoPick = {
  baseType: string;
  fromZone: string;
  count: number;
  galvanized?: number;
};

/**
 * Retreat step (RULES.md 39.5): the player loads the cargo, picks the command-sheet pool when the
 * reinforcements are empty (or "Auto" - spending a token), then clicks the destination. Nothing
 * is preselected.
 */
export function RetreatCard({
  name,
  faction,
  colorAlias,
  load: rawLoad,
  options,
  busy,
  tone,
  systemLabel,
  onRetreat,
}: {
  name: string;
  faction: string;
  colorAlias: string;
  load: RetreatLoad | null;
  options: RetreatOption[];
  busy: boolean;
  /** Of the only destination: gold when it is the next step. */
  tone: "primary" | "default";
  systemLabel: (position: string) => string;
  onRetreat: (
    destination: string,
    ionStormToken: boolean | undefined,
    cargo: RetreatCargoPick[] | undefined,
    tokenPool: string | undefined,
  ) => void;
}) {
  // Galvanized units have their own rows: the owner chooses which are carried (RULES.md 62.27).
  const load = rawLoad && { ...rawLoad, cargo: splitGalvanized(rawLoad.cargo) };
  const [picks, setPicks] = useState<Record<string, number>>(() =>
    load ? initialPicks(load) : {},
  );
  const [pool, setPool] = useState<string | null>(null);
  // Fighter II: how many fighters ride a ship instead of moving on their own (0 = all of them
  // move themselves) - `R_gravity_rift` notes/8.1.
  const [carriedFighters, setCarriedFighters] = useState(0);
  const fighterChoices = load?.fighterChoices ?? 0;
  const problem = load ? loadProblem(load, picks) : null;
  const pools = options.find((o) => (o.tokenPools?.length ?? 0) > 1)?.tokenPools ?? [];
  const zones = [...new Set(load?.cargo.map((c) => c.fromZone))];
  const cargo = load
    ? [
        ...zones.flatMap((fromZone) =>
          mergeGalvanized(
            Object.fromEntries(
              load.cargo
                .filter((c) => c.fromZone === fromZone)
                .map((c) => [c.baseType, picks[cargoKey(c)] ?? 0]),
            ),
          ).map((item) => ({ ...item, fromZone })),
        ),
        ...fighterCargo(carriedFighters),
      ]
    : undefined;

  return (
    <div className={styles.actionCard} data-retreat>
      <p>
        <b>{name}</b> retreats. All ships with movement withdraw to one adjacent system and place a
        command token there. Fighters and ground forces in space that are not carried are lost.
      </p>

      {load && (load.cargo.length > 0 || fighterChoices > 0) && (
        <div role="group" aria-label="Retreat cargo">
          <p>
            Cargo: {loadUsed(load, picks)} / {load.capacity} capacity
          </p>
          {load.cargo.map((c) => {
            const baseType = baseTypeOf(c.baseType);
            const asyncId = ASYNC_BY_BASE[baseType] ?? baseType;
            const unit = `${lookupUnit(asyncId, faction)?.name ?? baseType}${
              baseType === c.baseType ? "" : " (galvanized)"
            }`;
            return (
              <div key={cargoKey(c)} className={styles.cargoRow}>
                <span className={styles.cargoSprite}>
                  <Unit
                    unitType={asyncId}
                    colorAlias={colorAlias}
                    faction={faction}
                    scaleSprite
                  />
                </span>
                <span>
                  {unit} <small>{c.zoneName}</small>
                </span>
                <Stepper
                  bare
                  label={`${unit} from ${c.zoneName}`}
                  value={picks[cargoKey(c)] ?? 0}
                  max={c.count}
                  disabled={busy}
                  onChange={(next) => setPicks((prev) => ({ ...prev, [cargoKey(c)]: next }))}
                />
              </div>
            );
          })}
          {fighterChoices > 0 && (
            <div className={styles.cargoRow}>
              <span className={styles.cargoSprite}>
                <Unit
                  unitType={ASYNC_BY_BASE["fighter"] ?? "fighter"}
                  colorAlias={colorAlias}
                  faction={faction}
                  scaleSprite
                />
              </span>
              <span>
                Fighter II <small>transported</small>
              </span>
              <Stepper
                bare
                label="Fighter II - transported"
                value={carriedFighters}
                max={fighterChoices}
                disabled={busy}
                onChange={setCarriedFighters}
              />
            </div>
          )}
          {fighterChoices > 0 && (
            <p>
              <small>
                Fighters that are not transported move on their own (a transported one does not
                roll for the gravity rift).
              </small>
            </p>
          )}
          {problem && <p role="status">{problem}</p>}
        </div>
      )}

      {pools.length > 0 && (
        <div role="group" aria-label="Command sheet pool">
          <p>No command token in reinforcements - take it from:</p>
          <div className={styles.assignBtns}>
            {["auto", ...pools].map((key) => (
              <button
                key={key}
                type="button"
                className={buttonClass("default", "sm")}
                aria-pressed={pool === key}
                disabled={busy}
                onClick={() => setPool(key)}
              >
                {POOL_LABEL[key] ?? key}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className={styles.retreatDest}>
        {options.flatMap((o) =>
          // Ion Storm with the system's own wormhole: one button per wormhole (the token flips
          // only when the ships use it - C_exploration_cards).
          (o.ionStormChoice ? [true, false] : [undefined]).map((token) => {
            const needsPool = (o.tokenPools?.length ?? 0) > 1;
            return (
              <button
                key={`${o.position}:${String(token)}`}
                type="button"
                className={buttonClass(options.length === 1 && !options[0].ionStormChoice ? tone : "default", "lg")}
                disabled={busy || problem !== null || (needsPool && pool === null)}
                onClick={() =>
                  onRetreat(o.position, token, cargo, needsPool ? (pool ?? undefined) : undefined)
                }
              >
                <IconArrowBackUp size={16} aria-hidden="true" /> {systemLabel(o.position)}
                {token === true && " · via the Ion Storm token"}
                {token === false && " · via the system's own wormhole"}
              </button>
            );
          }),
        )}
      </div>
    </div>
  );
}
