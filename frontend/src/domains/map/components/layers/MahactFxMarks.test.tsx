import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { BenedictionMark } from "./MahactFxMarks";

it("Benediction uses its own gradients when another copy is mounted", () => {
  const from = { position: "102", systemId: "47", properties: { x: 0, y: 0 } } as Tile;
  const to = { ...from, position: "103" };
  const { container } = render(<svg>
    <BenedictionMark from={from} to={to} />
    <BenedictionMark from={from} to={to} />
  </svg>);
  const ids = new Set<string>();
  for (const mark of container.querySelectorAll("[data-mark='benediction']")) {
    for (const gradient of mark.querySelectorAll("defs [id]")) {
      expect(ids.has(gradient.id)).toBe(false);
      ids.add(gradient.id);
      expect(mark.querySelector(`[fill="url(#${gradient.id})"]`)).toBeInTheDocument();
    }
  }
  expect(ids.size).toBe(4);
});

it("binds the combat system and moves only the surviving stacks of the displaced player", () => {
  const from = { position: "102", systemId: "47", properties: { x: 0, y: 0 } } as Tile;
  const to = { ...from, position: "103", unitsByFaction: {
    sol: [{ entityId: "cv", entityType: "unit", count: 2 }],
    mahact: [{ entityId: "dn", entityType: "unit", count: 1 }],
  } } as Tile;
  const { container, rerender } = render(<svg><BenedictionMark from={from} to={to} moved={{ faction: "sol", color: "blue" }} /></svg>);
  expect(container.querySelectorAll("[data-origin='102'] [data-unit='cv']")).toHaveLength(2);
  expect(container.querySelector("[data-target='103'] [data-prison] path")).toBeInTheDocument();
  expect(container.querySelectorAll("text").length).toBe(0);
  expect(container.querySelector("[data-unit='dn']")).toBeNull();
  for (const moved of [undefined, { faction: "yin", color: "black" }]) {
    rerender(<svg><BenedictionMark from={from} to={to} moved={moved} /></svg>);
    expect(container.querySelector("[data-unit]")).toBeNull();
    const target = container.querySelector("[data-target='103']");
    expect(target?.querySelector("[data-prison] path")).toBeInTheDocument();
    expect(target?.querySelector("text")).toBeNull();
  }
});
