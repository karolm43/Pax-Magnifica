import { useId, type CSSProperties } from "react";
import cx from "clsx";
import { shortName } from "@/domains/game-shell/components/GameScreen/names";
import { summarizeRows } from "@/domains/map/components/SystemDossier/fleetMath";
import { playerRgb } from "@/domains/strategy/PlayerChip";
import type { PlayerData, Unit } from "@/entities/data/types";
import { armyValue } from "@/entities/game/playerUtils";
import { lookupUnit } from "@/entities/lookup/units";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { ordinal } from "../ordinal";
import panel from "./PlayerTab.module.css";
import styles from "./ArmyPanel.module.css";

/*
 * Army strength in words: the sum first, then the engine's six numbers (`src/core/army_strength.py`) with the best at
 * the table, one unit worked out, and the order of the armies with its sum. A die has ten sides and a cost is a whole
 * or a half, so every number is whole tenths: `tenth` only takes off the noise of floats, and what is shown adds up.
 */

type Six = "spaceArmyRes" | "groundArmyRes" | "spaceArmyHealth" | "groundArmyHealth" | "spaceArmyCombat" | "groundArmyCombat";

const MEASURES: { label: string; note: string; space: Six; ground: Six }[] = [
  { label: "Cost", note: "resources these units cost", space: "spaceArmyRes", ground: "groundArmyRes" },
  { label: "Can take", note: "hits: 1 a unit, 2 with SUSTAIN DAMAGE", space: "spaceArmyHealth", ground: "groundArmyHealth" },
  { label: "Deals", note: "hits in one round of combat, on average", space: "spaceArmyCombat", ground: "groundArmyCombat" },
];

/** Units the example is taken from, the plainest first. */
const EXAMPLES = ["ca", "dd", "cv", "dn", "ws", "fs", "mf", "ff", "gf"];

const tenth = (value: number) => Math.round((value || 0) * 10) / 10;
const hits = (n: number) => `${n} ${n === 1 ? "hit" : "hits"}`;

/** Whose the best number is; the emblems alone when several share it. */
function Best({ player, players, field }: { player: PlayerData; players: PlayerData[]; field: Six }) {
  const best = Math.max(...players.map((p) => tenth(p[field])));
  if (players.length < 2) return null;
  if (best === 0) return <small>nobody has any</small>;
  const owners = players.filter((p) => tenth(p[field]) === best);
  const others = owners.filter((p) => p.color !== player.color);
  const emblems = others.length > 0 && (
    <span className={styles.emblems} role="img" aria-label={others.map(shortName).join(", ")} title={others.map(shortName).join(", ")}>
      {others.map((p) => (
        <CircularFactionIcon key={p.color} faction={p.faction} size={16} />
      ))}
    </span>
  );
  if (others.length < owners.length) {
    return (
      <small data-leads>
        best at the table{emblems && <> with {emblems}</>}
      </small>
    );
  }
  return (
    <small>
      best {emblems} {others.length === 1 && shortName(others[0])} {best}
    </small>
  );
}

/** One unit of this player's on the board, as its box on the faction sheet has it. */
function exampleUnit(player: PlayerData): Unit | undefined {
  return EXAMPLES.filter((id) => (player.unitCounts?.[id]?.deployedCount ?? 0) > 0)
    .map((id) => lookupUnit(id, player.faction, player))
    .find((unit) => unit?.combatHitsOn != null) ?? undefined;
}

function Example({ unit }: { unit: Unit }) {
  const dice = unit.combatDieCount ?? 1;
  const hitsOn = unit.combatHitsOn ?? 10;
  const sides = 11 - hitsOn;
  const { cost, hitPoints, expectedHits } = summarizeRows([{ asyncId: unit.asyncId, unit, count: 1, sustained: 0 }]);
  const deals = tenth(expectedHits);
  return (
    <>
      {unit.name}, for example, costs {cost}, takes {hits(hitPoints)} and rolls{" "}
      {dice === 1 ? "1 die that hits" : `${dice} dice that hit`} on {hitsOn === 10 ? "a 10" : `${hitsOn} or more`}: {sides} of
      10 sides, so {dice > 1 && `${dice} × ${tenth(sides / 10)} = `}{deals} {deals === 1 ? "hit" : "hits"} a round on average.
    </>
  );
}

export function ArmyPanel({
  player,
  players,
  rankings,
}: {
  player: PlayerData;
  players: PlayerData[];
  /** Place of every army, by faction. */
  rankings?: Record<string, number>;
}) {
  const order = [...players].sort((a, b) => tenth(armyValue(b)) - tenth(armyValue(a)));
  const longest = Math.max(1, ...order.map(armyValue));
  const place = rankings?.[player.faction];
  const tied = players.filter((p) => rankings?.[p.faction] === place).length > 1;
  const take = tenth((player.spaceArmyHealth ?? 0) + (player.groundArmyHealth ?? 0));
  const deal = tenth((player.spaceArmyCombat ?? 0) + (player.groundArmyCombat ?? 0));
  const orderId = useId();
  const example = exampleUnit(player);
  return (
    <section className={cx(panel.panel, styles.army)} aria-label="Army strength">
      <h3 className={panel.panelTitle}>Army strength</h3>
      <p className={styles.lead}>
        {take === 0
          ? "No ships, infantry or mechs on the board"
          : `Can take ${hits(take)} and deals about ${deal} a round`}
        {place && players.length > 1 && `: ${tied ? "tied for " : ""}${ordinal(place)} of ${players.length}`}
      </p>
      <p className={panel.hint}>
        Space and planets together. Not counted: space docks, PDS, damage already taken, and cards, abilities or
        technologies that change rolls.
      </p>
      <div className={styles.body}>
        <div className={styles.numbers}>
          <table className={styles.six} aria-label="What the army is worth">
            <thead>
              <tr>
                <td />
                <th scope="col">In space</th>
                <th scope="col">On planets</th>
              </tr>
            </thead>
            <tbody>
              {MEASURES.map(({ label, note, space, ground }) => (
                <tr key={label}>
                  <th scope="row">
                    {label}
                    <small>{note}</small>
                  </th>
                  {[space, ground].map((field) => (
                    <td key={field}>
                      <b>{tenth(player[field])}</b>
                      <Best player={player} players={players} field={field} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className={styles.source}>
            <b>Where the numbers come from:</b> every unit on the board is added up. {example && <Example unit={example} />}
          </p>
        </div>
        <div className={styles.table}>
          <h4 id={orderId}>Strongest at the table</h4>
          <ol className={styles.order} aria-labelledby={orderId}>
            {order.map((p) => (
              <li key={p.color} aria-current={p.color === player.color || undefined}>
                <span className={styles.place}>{rankings?.[p.faction]}</span>
                <CircularFactionIcon faction={p.faction} size={20} />
                <span className={styles.name}>{shortName(p)}</span>
                <span className={styles.bar} aria-hidden="true">
                  <span style={{ width: `${(armyValue(p) / longest) * 100}%`, "--c": playerRgb(p.color) } as CSSProperties} />
                </span>
                <span className={styles.value}>{tenth(armyValue(p))}</span>
              </li>
            ))}
          </ol>
          <p className={styles.source}>
            <b>{shortName(player)}:</b> {tenth(armyValue(player))} = {hits(take)} it can take + 2 × {deal} it deals
          </p>
        </div>
      </div>
    </section>
  );
}
