import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DiceRolls, SpaceCannonLog } from "./SpaceCannonParts";

describe("SpaceCannonLog wording (T-0876)", () => {
  it("the cannon log says the roller fired at the target", () => {
    render(
      <SpaceCannonLog
        log={[
          {
            roller: "sol",
            target: "hacCanon",
            hits: 1,
            passed: false,
            rolls: [],
            destroyed: {},
          },
        ]}
        nameOf={(key) => (key === "sol" ? "Sol" : "Hacan")}
      />,
    );
    const row = screen.getByRole("listitem");
    expect(row).toHaveTextContent("Sol fired at Hacan");
    expect(row.textContent).not.toContain("Sol to Hacan");
  });

  it("a modified die reads its raw and modified value with a real space", () => {
    const { container } = render(
      <DiceRolls
        rolls={[
          {
            baseType: "pds",
            asyncId: "pds",
            name: "PDS",
            hitsOn: 6,
            position: "000",
            zone: "space",
            dice: [7],
            hits: 1,
            modifier: -1,
            extraDice: 0,
          },
        ]}
      />,
    );
    expect(container.textContent).toContain("7 to 6");
    expect(container.textContent).not.toContain("7to");
  });
});
