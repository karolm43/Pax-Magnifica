import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { BenedictionMark } from "./MahactFxMarks";

it("binds the combat system and moves only the surviving stacks of the displaced player", () => {
  const from = { position: "102", systemId: "47", properties: { x: 0, y: 0 } } as Tile;
  const to = { ...from, position: "103", unitsByFaction: {
    sol: [{ entityId: "cv", entityType: "unit", count: 2 }],
    mahact: [{ entityId: "dn", entityType: "unit", count: 1 }],
  } } as Tile;
  const { container, rerender } = render(<svg><BenedictionMark from={from} to={to} moved={{ faction: "sol", color: "blue" }} /></svg>);
  expect(container.querySelector("[data-origin='102'] [data-unit='cv']")).not.toBeNull();
  expect(container.querySelector("[data-target='103']")?.textContent).toBe("NO RETREAT");
  expect(container.querySelector("[data-unit='dn']")).toBeNull();
  rerender(<svg><BenedictionMark from={from} to={to} /></svg>);
  expect(container.querySelector("[data-unit]")).toBeNull();
});
