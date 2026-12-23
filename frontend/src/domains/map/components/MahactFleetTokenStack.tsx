import { getColorAlias } from "@/entities/lookup/colors";
import { FleetTokenStackBase } from "./FleetTokenStackBase";
import { CommandCounter } from "./CommandCounter";

type MahactFleetTokenStackProps = {
  count: number;
  colorAlias: string;
  faction: string;
  mahactEdict: string[];
};

export function MahactFleetTokenStack({
  count,
  colorAlias,
  faction,
  mahactEdict,
}: MahactFleetTokenStackProps) {
  return (
    <FleetTokenStackBase
      name="Fleet"
      label={`${count + mahactEdict.length}${mahactEdict.length > 0 ? "*" : ""}`}
      baseCount={count}
      colorAlias={colorAlias}
      faction={faction}
      extraTokens={mahactEdict.map((edictColor, index) => (
        <CommandCounter key={index} colorAlias={getColorAlias(edictColor)} type="fleet" />
      ))}
    />
  );
}
