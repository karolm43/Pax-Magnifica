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
import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { DIE_STAGGER_MS } from "@/domains/battle/useBattleFx";
import { DEATH_ALIVE_MS, DevUnitHardwarePage } from "./DevUnitHardwarePage";

vi.mock("@/domains/battle/BattleFleet", () => ({
  BattleFleet: ({
    align,
    entryKey,
    views,
  }: {
    align: string;
    entryKey: string;
    views: { ship: { baseType: string }; dying: boolean; dieDelay: number }[];
  }) => (
    <div
      data-fleet={entryKey}
      data-align={align}
      data-ships={views.map((view) => view.ship.baseType).join(" ")}
      // The death preview (T-0166): how many of the side's units are dying, and their stagger.
      data-dying={views.filter((view) => view.dying).length}
      data-delays={views.map((view) => view.dieDelay).join(",")}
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

describe("/dev/units death preview (T-0166)", () => {
  /** The fleets of `?view=death`, in DOM order: space, heavy left, heavy right (T-0173), ground. */
  const rows = () => [...document.querySelectorAll("[data-fleet]")];
  const shipsIn = (row: Element) => row.getAttribute("data-ships") ?? "";
  const dyingIn = (row: Element) => Number(row.getAttribute("data-dying") ?? "0");
  const delaysIn = (row: Element) =>
    (row.getAttribute("data-delays") ?? "").split(",").map(Number);

  /** Mount `?view=death`, run the alive beat and return the rows as they stand afterwards. */
  function playDeath() {
    act(() => void vi.advanceTimersByTime(DEATH_ALIVE_MS));
    return rows();
  }

  it("stands the units alive, then kills both rows with the dying stagger", () => {
    vi.useFakeTimers();
    try {
      renderPage("?view=death");
      // Alive at mount: the preview shows what is about to die, not corpses. The heavy row (T-0173)
      // has both sides: dreadnought + war sun slot on the left, Super Dreadnought + flagship slot right.
      expect(rows().map(shipsIn)).toEqual([
        "fighter cruiser dreadnought",
        "dreadnought warsun tyrantslament",
        "dreadnought flagship tyrantslament",
        "infantry mech",
      ]);
      expect(rows().map(dyingIn)).toEqual([0, 0, 0, 0]);

      const [space, heavyLeft, heavyRight, ground] = playDeath();
      // T-0179: a Tyrant's Lament on each heavy side replays the fourth heavy death (T-0180).
      expect([space, heavyLeft, heavyRight, ground].map(dyingIn)).toEqual([3, 3, 3, 2]);
      // Staggered one unit after another, exactly as `useDyingShips` lays out a lost squadron.
      expect(delaysIn(space)).toEqual([0, DIE_STAGGER_MS, 2 * DIE_STAGGER_MS]);
      expect(delaysIn(heavyRight)).toEqual([0, DIE_STAGGER_MS, 2 * DIE_STAGGER_MS]);
      expect(delaysIn(ground)).toEqual([0, DIE_STAGGER_MS]);
      // All dying: the look itself comes from `BattleFleet` + the battle CSS (T-0165, T-0173).
      expect([space, heavyLeft, heavyRight, ground].map((r) => r.getAttribute("data-align"))).toEqual([
        "left",
        "left",
        "right",
        "left",
      ]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("Replay arms the death sequence again", () => {
    vi.useFakeTimers();
    try {
      renderPage("?view=death");
      expect(playDeath().map(dyingIn)).toEqual([3, 3, 3, 2]);

      fireEvent.click(screen.getByRole("button", { name: /Replay/ }));
      expect(rows().map(dyingIn)).toEqual([0, 0, 0, 0]);
      expect(playDeath().map(dyingIn)).toEqual([3, 3, 3, 2]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("?unit=pws: a Prototype War Sun I left and II right die with the war sun death (T-0174)", () => {
    vi.useFakeTimers();
    try {
      renderPage("?view=death&unit=pws");
      expect(rows().map(shipsIn)).toEqual(["warsun", "warsun"]);
      expect(playDeath().map(dyingIn)).toEqual([1, 1]);
      // Both sides; the real fleet (proto level, the war sun recipe) is covered in `WarSunDeath.test.tsx`.
      expect(rows().map((r) => r.getAttribute("data-align"))).toEqual(["left", "right"]);
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("/dev/units relic plumbing (T-0177)", () => {
  it("?view=relic: the Tyrant fights on both sides and both relics sit on the map", () => {
    renderPage("?view=relic");
    // The battle row: one Tyrant's Lament per side (the BattleFleet probe reports its ships).
    const fleets = [...document.querySelectorAll("[data-fleet]")];
    expect(fleets.map((fleet) => fleet.getAttribute("data-ships"))).toEqual([
      "tyrantslament",
      "tyrantslament",
    ]);
    expect(fleets.map((fleet) => fleet.getAttribute("data-align"))).toEqual(["left", "right"]);

    // The map at rest: the real map layers draw both relics with the owner's colour and ring.
    const tyrant = document.querySelector<HTMLElement>('[data-relic="tyrantslament"]');
    const orbital = document.querySelector<HTMLElement>('[data-relic="plenaryorbital"]');
    expect(tyrant, "Tyrant's Lament on the map").not.toBeNull();
    expect(orbital, "Plenary Orbital on the map").not.toBeNull();
    // The owner is `blk` (black, rgb 50 50 50), so the ring does not read as a player's hull.
    for (const relic of [tyrant!, orbital!]) {
      expect(relic.style.getPropertyValue("--owner-rgb")).toBe("50 50 50");
      expect(relic.querySelector("[data-relic-ring]")).not.toBeNull();
    }
  });

  it("?view=relic (T-0178): a dark-colour line-up and the crowded maps show the relic look", () => {
    renderPage("?view=relic");
    // Line-up: seven ordinary dreadnoughts of dark player colours, then four relics.
    const lineup = document.querySelector<HTMLElement>("[data-relic-lineup]")!;
    expect(lineup).not.toBeNull();
    expect(lineup.querySelectorAll('[role="img"]')).toHaveLength(11);
    expect(lineup.querySelectorAll("[data-relic-aura]")).toHaveLength(4);
    // The plain dreadnoughts carry none of the relic look.
    const plain = [...lineup.querySelectorAll<HTMLElement>('[role="img"]')].slice(0, 7);
    for (const img of plain) expect(img.closest("[data-relic]")).toBeNull();
    // Three map panels: at rest, crowded 100 % and crowded 55 % - every map relic has its aura.
    const figures = screen.getAllByRole("figure");
    expect(figures.filter((f) => /Crowded/.test(f.textContent ?? ""))).toHaveLength(2);
    const mapTyrants = figures
      .filter((f) => !f.hasAttribute("data-relic-lineup"))
      .flatMap((f) => [...f.querySelectorAll('[data-relic="tyrantslament"]')]);
    expect(mapTyrants).toHaveLength(3);
    for (const t of mapTyrants) expect(t.querySelector("[data-relic-aura]")).not.toBeNull();
  });
});
