import { FleetTokenStackBase } from "./FleetTokenStackBase";
import { ArmadaFleetTokenStack } from "./ArmadaFleetTokenStack";
import { MahactFleetTokenStack } from "./MahactFleetTokenStack";

type CommandTokenStackProps = {
  count: number;
  colorAlias: string;
  faction: string;
  type: "command" | "fleet";
  mahactEdict?: string[];
  hasArmadaBonus?: boolean;
  /** The top token as something to pick up (own tactic pool). */
  topTokenClassName?: string;
  /** The top token is in the player's hand: its place is empty and the number is one lower. */
  topTokenHeld?: boolean;
};

export function CommandTokenStack({
  count,
  colorAlias,
  faction,
  type,
  mahactEdict = [],
  hasArmadaBonus = false,
  topTokenClassName,
  topTokenHeld = false,
}: CommandTokenStackProps) {
  if (type === "fleet") {
    if (hasArmadaBonus) {
      return (
        <ArmadaFleetTokenStack
          count={count}
          colorAlias={colorAlias}
          faction={faction}
        />
      );
    }

    if (mahactEdict.length > 0) {
      return (
        <MahactFleetTokenStack
          count={count}
          colorAlias={colorAlias}
          faction={faction}
          mahactEdict={mahactEdict}
        />
      );
    }
  }

  const left = topTokenHeld ? Math.max(0, count - 1) : count;
  return (
    <FleetTokenStackBase
      label={left}
      baseCount={left}
      colorAlias={colorAlias}
      faction={faction}
      counterType={type}
      showBlankToken={left === 0}
      topTokenClassName={topTokenClassName}
    />
  );
}
