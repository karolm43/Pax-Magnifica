import { SuperDreadnoughtHardware } from "./SuperDreadnoughtHardware";
import type { UnitHardware } from "./unitHardware";
import "./unitHardware.css";

/** Hull hardware of a faction unit upgrade (rule U1), drawn over the sprite frame. */
export function UnitHardwareOverlay({
  hardware,
  colorAlias,
}: {
  hardware: UnitHardware;
  colorAlias: string;
}) {
  switch (hardware.kind) {
    case "super-dreadnought":
      return <SuperDreadnoughtHardware level={hardware.level} colorAlias={colorAlias} />;
  }
}
