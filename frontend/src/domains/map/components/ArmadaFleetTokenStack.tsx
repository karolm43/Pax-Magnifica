import { tokenArt, tokenArtNatural } from "@/shared/assets/tokenArt";
import { FleetTokenStackBase } from "./FleetTokenStackBase";

const ARMADA_BONUS = 2;

type ArmadaFleetTokenStackProps = {
  count: number;
  colorAlias: string;
  faction: string;
};

export function ArmadaFleetTokenStack({
  count,
  colorAlias,
  faction,
}: ArmadaFleetTokenStackProps) {
  return (
    <FleetTokenStackBase
      name="Fleet"
      label={`${count + ARMADA_BONUS}*`}
      baseCount={count}
      colorAlias={colorAlias}
      faction={faction}
      extraTokens={Array.from({ length: ARMADA_BONUS }, (_, index) => (
        <div key={index} style={{ position: "relative" }}>
          <img
            {...tokenArtNatural(`/command_token/fleet_${colorAlias}.png`)}
            alt={`${faction} armada fleet token`}
          />
          <img
            {...tokenArt("/command_token/fleet_armada.png")}
            alt="armada"
            style={{
              position: "absolute",
              top: "50%",
              left: "50%",
              transform: "translate(-50%, -30%)",
              height: "45px",
              zIndex: 1,
            }}
          />
        </div>
      ))}
    />
  );
}
