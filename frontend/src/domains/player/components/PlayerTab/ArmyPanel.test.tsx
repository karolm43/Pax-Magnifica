import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { PlayerData } from "@/entities/data/types";
import { calculateArmyRankings } from "@/entities/game/playerUtils";
import { ArmyPanel } from "./ArmyPanel";

const FACTIONS = ["sol", "hacan", "letnev", "saar", "xxcha", "yin", "winnu", "muaat"];

type Army = [cost: number, take: number, deal: number, groundCost: number, groundTake: number, groundDeal: number];
const seat = (faction: string, [cost, take, deal, groundCost, groundTake, groundDeal]: Army, over: Partial<PlayerData> = {}) =>
  ({
    faction, color: `color-${faction}`,
    spaceArmyRes: cost, spaceArmyHealth: take, spaceArmyCombat: deal,
    groundArmyRes: groundCost, groundArmyHealth: groundTake, groundArmyCombat: groundDeal,
    ...over,
  }) as unknown as PlayerData;

const units = (unitsOwned: string[], onBoard: Record<string, number>) => ({
  unitsOwned,
  unitCounts: Object.fromEntries(Object.entries(onBoard).map(([id, deployedCount]) => [id, { deployedCount, unitCap: 8 }])),
});

function show(players: PlayerData[], shown = players[0]) {
  render(<ArmyPanel player={shown} players={players} rankings={calculateArmyRankings(players)} />);
}

/** What is read, without the line breaks and double spaces of the markup. */
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();
const cells = (name: RegExp) => within(screen.getByRole("row", { name })).getAllByRole("cell");
const order = () => within(screen.getByRole("list", { name: "Strongest at the table" })).getAllByRole("listitem").map(text);
const lead = () => text(screen.getByText(/^(Can take \d+ hits?|No ships)/));
const source = () => text(screen.getByText("Where the numbers come from:").parentElement);
const sum = () => text(screen.getByText(/it can take \+ 2/));

// Float noise as the engine sends it (`count * dice * (11 - hits_on) / 10`).
const STRONG: Army = [10.5, 6, 1.4000000000000001, 2.5, 5, 1.5];
const WEAK: Army = [9, 5, 1.3, 1, 2, 0.6000000000000001];
const NONE: Army = [0, 0, 0, 0, 0, 0];

describe("Army strength on the Player page (T-0925)", () => {
  it("says the whole in one sentence before any table", () => {
    show([seat("sol", WEAK), seat("hacan", STRONG)]);
    expect(lead()).toBe("Can take 7 hits and deals about 1.9 a round: 2nd of 2");
  });

  it("names whose the best number is", () => {
    show([seat("sol", WEAK), seat("hacan", STRONG)]);
    const [space, ground] = cells(/^Can take/);
    expect(text(space)).toBe("5best Hacan 6");
    expect(within(space).getByRole("img", { name: "Hacan" })).toBeInTheDocument();
    expect(text(ground)).toBe("2best Hacan 5");
  });

  it("shows the emblems of all who share the best number", () => {
    show([seat("sol", WEAK), seat("hacan", STRONG), seat("yin", STRONG)]);
    const [space] = cells(/^Deals/);
    expect(text(space)).toBe("1.3best 1.4");
    expect(within(space).getByRole("img", { name: "Hacan, Yin" })).toBeInTheDocument();
  });

  it("says that the shown player is best, and with whom", () => {
    show([seat("sol", STRONG), seat("hacan", [...STRONG.slice(0, 3), 0, 0, 0] as Army)]);
    const [space, ground] = cells(/^Cost/);
    expect(text(space)).toBe("10.5best at the table with");
    expect(within(space).getByRole("img", { name: "Hacan" })).toBeInTheDocument();
    expect(text(ground)).toBe("2.5best at the table");
  });

  it("adds up on paper: the sentence, the order and its sum come from the six numbers", () => {
    const players = [seat("sol", WEAK), seat("hacan", STRONG), seat("yin", [3, 3, 0.1, 0.5, 1, 0.2])];
    for (const shown of players) {
      const { unmount } = render(<ArmyPanel player={shown} players={players} rankings={calculateArmyRankings(players)} />);
      const number = (name: RegExp) => cells(name).map((cell) => Number(cell.querySelector("b")!.textContent));
      const tenths = (values: number[]) => values.reduce((a, b) => a + Math.round(b * 10), 0);
      const [, take, deal] = /take ([\d.]+) hits? and deals about ([\d.]+)/.exec(lead())!.map(Number);
      expect(tenths(number(/^Can take/))).toBe(Math.round(take * 10));
      expect(tenths(number(/^Deals/))).toBe(Math.round(deal * 10));
      const [, total, sumTake, sumDeal] = /: ([\d.]+) = ([\d.]+) hits? it can take \+ 2 × ([\d.]+) it deals$/.exec(sum())!.map(Number);
      expect([sumTake, sumDeal]).toEqual([take, deal]);
      expect(Math.round(total * 10)).toBe(Math.round(take * 10) + 2 * Math.round(deal * 10));
      const row = screen.getAllByRole("listitem").find((item) => item.getAttribute("aria-current") === "true")!;
      expect(row).toHaveTextContent(new RegExp(`${total}$`));
      unmount();
    }
  });

  it("orders the armies with the number behind each bar", () => {
    show([seat("sol", WEAK), seat("hacan", STRONG)]);
    expect(order()).toEqual(["1Hacan16.8", "2Sol10.8"]);
    expect(sum()).toBe("Sol: 10.8 = 7 hits it can take + 2 × 1.9 it deals");
  });

  it("gives equal armies the same place and says that it is shared", () => {
    const players = [seat("sol", STRONG), seat("hacan", STRONG), seat("yin", WEAK)];
    show(players, players[1]);
    expect(lead()).toMatch(/: tied for 1st of 3$/);
    expect(order()).toEqual(["1Sol16.8", "1Hacan16.8", "3Yin10.8"]);
  });

  it.each([
    ["a plain ship", units(["cruiser", "carrier"], { ca: 1, cv: 2 }), "Cruiser I, for example, costs 2, takes 1 hit and rolls 1 die that hits on 7 or more: 4 of 10 sides, so 0.4 hits a round on average."],
    ["its upgrade", units(["cruiser2"], { ca: 1 }), "Cruiser II, for example, costs 2, takes 1 hit and rolls 1 die that hits on 6 or more: 5 of 10 sides, so 0.5 hits a round on average."],
    ["SUSTAIN DAMAGE", units(["cruiser", "dreadnought"], { ca: 0, dn: 1 }), "Dreadnought I, for example, costs 4, takes 2 hits and rolls 1 die that hits on 5 or more: 6 of 10 sides, so 0.6 hits a round on average."],
    ["several dice", units(["warsun"], { ws: 1 }), "War Sun, for example, costs 12, takes 2 hits and rolls 3 dice that hit on 3 or more: 8 of 10 sides, so 3 × 0.8 = 2.4 hits a round on average."],
    ["infantry alone", units(["infantry", "pds"], { gf: 3, pd: 2 }), "Infantry I, for example, costs 0.5, takes 1 hit and rolls 1 die that hits on 8 or more: 3 of 10 sides, so 0.3 hits a round on average."],
  ])("works the numbers out on a unit of this player: %s", (_, owned, sentence) => {
    show([seat("sol", WEAK, owned)]);
    expect(source()).toBe(`Where the numbers come from: every unit on the board is added up. ${sentence}`);
  });

  it("gives no example without an army, and calls nobody best at nothing", () => {
    show([seat("sol", NONE, units(["infantry", "pds"], { gf: 0, pd: 2 })), seat("hacan", NONE)]);
    expect(lead()).toBe("No ships, infantry or mechs on the board: tied for 1st of 2");
    expect(source()).toBe("Where the numbers come from: every unit on the board is added up.");
    expect(cells(/^Cost/).map(text)).toEqual(["0nobody has any", "0nobody has any"]);
  });

  it.each([1, 3, 8])("lists a table of %i", (n) => {
    show(FACTIONS.slice(0, n).map((faction, i) => seat(faction, [n - i, n - i, 1, 0, 0, 0])));
    expect(order()).toHaveLength(n);
    // Alone there is nobody to be compared with.
    expect(lead()).toBe(`Can take ${n} ${n === 1 ? "hit" : "hits"} and deals about 1 a round${n === 1 ? "" : `: 1st of ${n}`}`);
    expect(screen.queryAllByText(/best at the table/)).toHaveLength(n === 1 ? 0 : 3);
  });
});
