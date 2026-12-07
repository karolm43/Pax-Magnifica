/**
 * /dev/units as the user sees it (T-0158): the entrance plays on every visit, every showcased
 * ship fires in a salvo, and the Replay chip remounts the preview with fresh arrival keys.
 *
 * `BattleFleet` and `VolleyLayer` are replaced by probes - the arrival key and the bolts are
 * exactly what this page hands them, and the probes keep the layout/DOM of an animation out of
 * the assertions. The probes render inside the battle field, so every volley carries the fleets
 * of its own battle as siblings.
 */
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { DevUnitHardwarePage } from "./DevUnitHardwarePage";

vi.mock("@/domains/battle/BattleFleet", () => ({
  BattleFleet: ({
    align,
    entryKey,
    views,
  }: {
    align: string;
    entryKey: string;
    views: { ship: { baseType: string } }[];
  }) => (
    <div
      data-fleet={entryKey}
      data-align={align}
      data-ships={views.map((view) => view.ship.baseType).join(" ")}
    />
  ),
}));

vi.mock("@/domains/battle/BattleVolley", () => ({
  BATTLE_BACKGROUND: { space: "", ground: "" },
  VolleyLayer: ({
    volley,
  }: {
    volley: { bolts: { from: string; baseType: string; shot: number }[] };
  }) => (
    <div
      data-volley
      data-bolts={volley.bolts.map((bolt) => `${bolt.from}|${bolt.baseType}|${bolt.shot}`).join(" ")}
    />
  ),
}));

type BoltRef = { from: string; baseType: string; shot: number };

const renderPage = (search: string) =>
  render(
    <MemoryRouter initialEntries={[`/dev/units${search}`]}>
      <DevUnitHardwarePage />
    </MemoryRouter>,
  );

/** Every arrival key the page handed to `BattleFleet` in the current render. */
const fleetKeys = () =>
  [...document.querySelectorAll("[data-fleet]")].map((fleet) => fleet.getAttribute("data-fleet") ?? "");

/** The bolts of one salvo, unfolded from the probe's attribute. */
function boltRefs(volley: Element): BoltRef[] {
  return (volley.getAttribute("data-bolts") ?? "")
    .split(" ")
    .filter(Boolean)
    .map((token) => {
      const [from = "", baseType = "", shot = "0"] = token.split("|");
      return { from, baseType, shot: Number(shot) };
    });
}

/**
 * Every side that fires does so with ALL its ships: `VolleyLayer` picks the shooter as
 * `shipsOfType[shot % ships]`, so a side needs one distinct `shot` per ship of each base type.
 * A side with no bolts is the silent comparison row (`plain`) and is skipped.
 */
function expectEveryShipFires(where: string) {
  const volleys = [...document.querySelectorAll("[data-volley]")];
  expect(volleys.length, `${where}: no salvo`).toBeGreaterThan(0);
  for (const volley of volleys) {
    const bolts = boltRefs(volley);
    expect(bolts.length, `${where}: empty salvo`).toBeGreaterThan(0);
    const fleets = [...(volley.parentElement?.querySelectorAll("[data-fleet]") ?? [])];
    expect(fleets.length, `${where}: a battle needs two fleets`).toBe(2);
    let anyFired = false;
    for (const fleet of fleets) {
      const align = fleet.getAttribute("data-align") ?? "";
      const fired = bolts.filter((bolt) => bolt.from === align);
      if (fired.length === 0) continue;
      anyFired = true;
      const ships = new Map<string, number>();
      for (const base of (fleet.getAttribute("data-ships") ?? "").split(" ").filter(Boolean)) {
        ships.set(base, (ships.get(base) ?? 0) + 1);
      }
      for (const [base, count] of ships) {
        const shots = new Set(fired.filter((bolt) => bolt.baseType === base).map((bolt) => bolt.shot));
        expect(shots.size, `${where}: ${base} fires ${shots.size} of ${count} ships`).toBeGreaterThanOrEqual(
          count,
        );
      }
    }
    expect(anyFired, `${where}: nobody fires`).toBe(true);
  }
}

/** Every battle view of the page (the T-0146 looks included), at one look each. */
const BATTLE_VIEWS = [
  "?view=battle",
  "?view=ground&unit=letani",
  "?view=destroyer&unit=swa",
  "?view=cruiser&unit=se",
  "?view=titan",
  "?view=heavy&unit=exo",
  "?view=cvhcf&unit=cv",
  // The T-0146 comparison row: plain carriers and fighters fire on both sides.
  "?view=all146",
];

describe("/dev/units arrivals (T-0158)", () => {
  it("gives every mount of the page its own arrival keys", () => {
    const first = renderPage("?view=battle&entry=1");
    const firstKeys = fleetKeys();
    expect(firstKeys.length).toBe(2);
    first.unmount();

    renderPage("?view=battle&entry=1");
    const secondKeys = fleetKeys();
    expect(secondKeys.length).toBe(firstKeys.length);
    expect(new Set([...firstKeys, ...secondKeys]).size).toBe(firstKeys.length * 2);
  });

  it("remounts the preview with fresh keys on Replay", () => {
    renderPage("?view=battle");
    const before = fleetKeys();
    const volleyBefore = document.querySelector("[data-volley]");
    expect(before.length).toBe(2);

    fireEvent.click(screen.getByRole("button", { name: /Replay/ }));

    const after = fleetKeys();
    expect(after.length).toBe(before.length);
    expect(new Set([...before, ...after]).size).toBe(before.length * 2);
    // A new node, not the same one re-rendered: the arrival effect and the salvo run again.
    expect(document.querySelector("[data-volley]")).not.toBe(volleyBefore);
  });
});

describe("/dev/units salvos (T-0158)", () => {
  it("fires every showcased ship in every battle view", () => {
    for (const search of BATTLE_VIEWS) {
      const { unmount } = renderPage(search);
      expectEveryShipFires(search);
      unmount();
    }
  });
});
