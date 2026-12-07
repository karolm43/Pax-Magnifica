import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { FactionUnit } from "@/shared/ui/Unit/factionUnit";
import { FlightEngines } from "./FlightEngines";

/**
 * T-0138 (rule U1 "Final how": motion only): on the map flight replay the L1Z1X Super Dreadnought
 * burns red, II hotter and longer, with a red ignition burst at launch; every other ship keeps
 * the stock engines.
 */

// Read from disk: a `?raw` CSS import is not the source text under vitest.
const flightCss = readFileSync(resolve(__dirname, "FlightEngines.module.css"), "utf8");

const SDN = (level: 1 | 2): FactionUnit => ({ unitId: "l1z1x_dreadnought", level });

function flight(unitType: string, factionUnit: FactionUnit | null) {
  const { container } = render(
    <FlightEngines unitType={unitType} colorAlias="red" x={0} y={0} zIndex={1} factionUnit={factionUnit} />,
  );
  const group = container.querySelector<HTMLElement>("[aria-hidden='true']")!;
  const nozzle = group.querySelector<HTMLElement>("[class*='nozzle']")!;
  return {
    tag: group.getAttribute("data-sdn"),
    ignite: group.querySelector("[data-sdn-ignite]") !== null,
    flame: parseFloat(nozzle.style.width),
  };
}

describe("FlightEngines for the Super Dreadnought", () => {
  it("II burns longer than I, and I longer than a plain dreadnought; both ignite at launch", () => {
    const plain = flight("dn", null);
    const one = flight("dn", SDN(1));
    const two = flight("dn", SDN(2));
    expect([plain.tag, one.tag, two.tag]).toEqual([null, "1", "2"]);
    expect([plain.ignite, one.ignite, two.ignite]).toEqual([false, true, true]);
    expect(one.flame).toBeGreaterThan(plain.flame);
    expect(two.flame).toBeGreaterThan(one.flame);
  });

  it("keeps the stock engines for another faction unit", () => {
    // A carrier from a mod source with no U1 look (`assets/data/units/theodisi_units.json`): the look
    // is keyed by the faction unit, not by the ship type (Sol's Advanced Carrier got its drives in T-0146).
    const plain = flight("cv", null);
    const other = flight("cv", { unitId: "morpha_carrier", level: 2 });
    expect(other.tag).toBeNull();
    expect(other.ignite).toBe(false);
    expect(other.flame).toBe(plain.flame);
  });

  it("gives II only a faint STATIC red halo on the map at rest", () => {
    const stackCss = readFileSync(resolve(__dirname, "..", "UnitStack.module.css"), "utf8");
    const rule = stackCss.match(/\.stackWrapper\[data-sdn="2"\] :global\(\.unit-sprite\) \{([^}]*)\}/);
    expect(rule).not.toBeNull();
    expect(rule![1]).toMatch(/filter: drop-shadow/);
    expect(rule![1]).not.toMatch(/animation|transition/);
    expect(stackCss).not.toMatch(/data-sdn="1"/);
  });

  it("has red flame styles and hides engines and ignition under reduced motion", () => {
    expect(flightCss).toMatch(/\.engines\[data-sdn\] \.flame \{/);
    expect(flightCss).toMatch(/\.engines\[data-sdn="2"\] \.flame \{[^}]*animation-duration/);
    expect(flightCss).toMatch(/\.ignite \{[^}]*animation: sdnIgnite/);
    // `.ignite` lives inside `.engines`, which reduced motion removes.
    expect(flightCss).toMatch(/prefers-reduced-motion: reduce\) \{\s*\.engines,/);
  });
});
