import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { PlayerData } from "@/entities/data/types";
import { getUnitData } from "@/entities/lookup/units";
import type { Tile } from "@/entities/game/types";
import { empireStats } from "../empireStats";
import { PlayerBoard } from "./PlayerBoard";
import { dockProductionTip, unitProductionTip } from "./productionTips";
import { statBoxes, unitKeywords, upgradeStrip } from "./sheetUnits";

vi.mock("@/state/useGameContext", () => ({
  useGameContext: () => undefined,
  useGameData: () => undefined,
  useDecalOverrides: () => ({ decalOverrides: {} }),
}));

const unit = (id: string) => getUnitData(id)!;

const muaat = (patch: Partial<PlayerData> = {}) =>
  ({
    discordId: "p1",
    color: "red",
    faction: "muaat",
    displayName: "Umbat",
    abilities: ["star_forge", "gashlai_physiology"],
    unitsOwned: [
      "muaat_flagship", "muaat_warsun", "muaat_mech", "cruiser", "dreadnought", "destroyer",
      "pds", "carrier2", "fighter", "infantry", "spacedock",
    ],
    unitCounts: { gf: { deployedCount: 4, unitCap: 12 }, fs: { deployedCount: 0, unitCap: 1 } },
    leaders: [
      { id: "muaatagent", type: "agent", exhausted: true, locked: false, tgCount: 0, active: false },
      { id: "muaatcommander", type: "commander", exhausted: false, locked: true, tgCount: 0, active: false },
      { id: "muaathero", type: "hero", exhausted: false, locked: false, purged: true, tgCount: 0, active: false },
    ],
    leaderIDs: ["muaatagent", "muaatcommander", "muaathero"],
    tacticalCC: 3,
    fleetCC: 4,
    strategicCC: 2,
    ccReinf: 7,
    tg: 5,
    commodities: 1,
    commoditiesTotal: 4,
    planets: [],
    exhaustedPlanets: [],
    resources: 0, totResources: 0, influence: 0, totInfluence: 0,
    optimalResources: 0, totOptimalResources: 0, optimalInfluence: 0, totOptimalInfluence: 0,
    flexValue: 0, totFlexValue: 0,
    ...patch,
  }) as unknown as PlayerData;

/** Home system: 4 destroyers (fleet pool 4 is full), PRODUCTION 5 for red. */
const HOME: Record<string, Tile> = {
  "000": {
    position: "000",
    unitsByFaction: { muaat: [{ entityId: "dd", entityType: "unit", count: 4 }] },
    planets: { muaat: { controlledBy: "muaat", unitsByFaction: {} } },
    productionByColor: { red: 5 },
  } as unknown as Tile,
};

const board = (patch: Partial<PlayerData> = {}, tiles: Record<string, Tile> = HOME) => {
  const player = muaat(patch);
  return <PlayerBoard player={player} empire={empireStats(player, tiles)} />;
};

describe("sheetUnits: what a unit box prints", () => {
  it("keeps only the stat boxes of the printed sheet", () => {
    const labels = (id: string) => statBoxes(unit(id)).map((s) => s.label);
    expect(labels("cruiser")).toEqual(["Cost", "Combat", "Move", "Capacity"]);
    expect(labels("destroyer")).toEqual(["Cost", "Combat", "Move"]);
    expect(labels("infantry")).toEqual(["Cost", "Combat"]);
    expect(labels("spacedock")).toEqual([]);
    expect(labels("pds")).toEqual([]);
    expect(statBoxes(unit("infantry"))[0]).toEqual({ label: "Cost", value: "1", times: 2 });
  });

  it("spells out the keywords from unit data", () => {
    expect(unitKeywords(unit("muaat_warsun"))).toEqual(["Sustain Damage", "Bombardment 3 (x3)"]);
    expect(unitKeywords(unit("spacedock"))).toEqual(["Production X"]);
  });

  it("marks the upgrade strip as researched on the upgraded unit", () => {
    expect(upgradeStrip(unit("carrier"))?.researched).toBe(false);
    expect(upgradeStrip(unit("carrier2"))?.researched).toBe(true);
    expect(upgradeStrip(unit("mech"))).toBeNull();
  });
});

describe("PlayerBoard", () => {
  it("lays out leaders with their live state and the mech", () => {
    render(board());
    const wing = within(screen.getByRole("region", { name: "Leaders and mech" }));
    expect(wing.getByRole("button", { name: "Umbat, agent, exhausted" })).toBeInTheDocument();
    expect(wing.getByRole("button", { name: "Magmus, commander, locked" })).toHaveTextContent(
      "Produce a war sun.",
    );
    expect(wing.getByRole("button", { name: /, hero, purged$/ })).toBeInTheDocument();
    expect(wing.getByRole("button", { name: /^Ember Colossus, 0 of 4 deployed/ })).toBeInTheDocument();
  });

  it("gives each of The Nomad's five leaders its own card", () => {
    const leader = (id: string, type: string, patch = {}) => ({
      id, type, exhausted: false, locked: false, tgCount: 0, active: false, ...patch,
    });
    const leaders = [
      leader("nomadagentartuno", "agent", { tgCount: 2 }),
      leader("nomadagentmercer", "agent", { exhausted: true }),
      leader("nomadagentthundarian", "agent"),
      leader("nomadcommander", "commander", { locked: true }),
      leader("nomadhero", "hero", { locked: true }),
    ] as PlayerData["leaders"];
    render(board({ faction: "nomad", leaders, leaderIDs: leaders?.map((l) => l.id) }));
    const wing = screen.getByRole("region", { name: "Leaders and mech" });
    // The wider wing hangs on this mark.
    expect(wing).toHaveAttribute("data-crowded");
    const agents = within(within(wing).getByRole("group", { name: "agent" }));
    expect(agents.getAllByRole("button")).toHaveLength(3);
    expect(agents.getByRole("button", { name: "Artuno the Betrayer, agent, ready" })).toHaveTextContent("2 TG");
    expect(agents.getByRole("button", { name: "Field Marshal Mercer, agent, exhausted" })).toBeInTheDocument();
    expect(within(wing).getByRole("button", { name: "Navarch Feng, commander, locked" })).toBeInTheDocument();
    expect(within(wing).getByRole("button", { name: "Ahk-Syl Siven, hero, locked" })).toBeInTheDocument();
  });

  it("prints the faction sheet: flagship, units with counts, abilities, commodities", () => {
    render(board());
    const sheet = within(screen.getByRole("region", { name: /faction sheet$/ }));
    expect(sheet.getByRole("button", { name: "The Inferno, 0 of 1 deployed" })).toBeInTheDocument();
    expect(sheet.getByRole("button", { name: "Infantry I, 4 of 12 deployed" })).toBeInTheDocument();
    expect(sheet.getByRole("button", { name: /^Carrier II,/ })).toBeInTheDocument();
    expect(sheet.getByRole("article", { name: "Carrier II" })).toHaveTextContent("Upgraded");
    // A box without rules text gives its room to the ship; one with rules text keeps it for the text.
    expect(sheet.getByRole("article", { name: "Carrier II" })).toHaveAttribute("data-roomy");
    expect(sheet.getByRole("article", { name: "Infantry I" })).toHaveAttribute("data-roomy");
    expect(sheet.getByRole("article", { name: "The Inferno" })).not.toHaveAttribute("data-roomy");
    expect(sheet.getByRole("region", { name: "Faction abilities" })).toHaveTextContent(/star forge/i);
    expect(sheet.getByLabelText("1 of 4 commodities")).toHaveTextContent("1 / 4");
  });

  it("shows an empty War Sun box when the player has none", () => {
    render(board({ faction: "sol", unitsOwned: ["carrier"] }, {}));
    expect(screen.getByRole("article", { name: "War Sun" })).toHaveTextContent(
      "Requires War Sun technology",
    );
  });

  it("shows the command pools, trade goods and a full fleet pool warning", () => {
    render(board());
    const wing = within(screen.getByRole("region", { name: "Command sheet" }));
    expect(wing.getByRole("group", { name: "Tactic pool: 3 command tokens" })).toBeInTheDocument();
    expect(wing.getByRole("group", { name: "Strategy pool: 2 command tokens" })).toBeInTheDocument();
    expect(wing.getByRole("group", { name: "Trade goods: 5" })).toBeInTheDocument();
    expect(wing.getByRole("group", { name: "Fleet pool: 4 command tokens" })).toHaveTextContent(
      "Full 4/4",
    );
    expect(wing.getByTitle(/Fleet pool full/)).toBeInTheDocument();
  });

  it("keeps a high token count in one bounded pile per pool, the rest as +n (T-0444)", () => {
    render(
      board({
        tacticalCC: 8,
        fleetCC: 10,
        mahactEdict: ["hacan", "sol"],
        strategicCC: 8,
        ccReinf: 16,
        tg: 20,
      }),
    );
    const wing = within(screen.getByRole("region", { name: "Command sheet" }));
    const pool = (name: string | RegExp) => within(wing.getByRole("group", { name }));
    const drawn = (p: ReturnType<typeof pool>, name: RegExp) =>
      p.queryAllByRole("img", { hidden: true, name }).length;

    const tactic = pool("Tactic pool: 8 command tokens");
    expect(drawn(tactic, /command token$/)).toBe(7);
    expect(tactic.getByText("+1")).toBeInTheDocument();

    const fleet = pool("Fleet pool: 12 command tokens (2 from Edict)");
    expect(fleet.getByText("12*")).toBeInTheDocument();
    expect(drawn(fleet, /fleet token$/)).toBe(7);
    // The pool says 12 (10 own + 2 Edict); the pile's +3 counts only the player's own tokens.
    expect(
      fleet.getByRole("img", { name: "+3 more of your fleet tokens (7 of 10 drawn)" }),
    ).toHaveTextContent("+3");
    expect(fleet.getByText("+3")).toHaveAttribute(
      "title",
      "+3 more of your fleet tokens (7 of 10 drawn)",
    );

    const strategy = pool("Strategy pool: 8 command tokens");
    expect(drawn(strategy, /command token$/)).toBe(7);
    expect(strategy.getByText("+1")).toBeInTheDocument();

    const reinf = pool(/^Reinforcements: 16 of 16/);
    expect(drawn(reinf, /command token$/)).toBe(7);
    expect(reinf.getByText("+9")).toBeInTheDocument();

    const tg = pool("Trade goods: 20");
    expect(tg.getByText("20")).toBeInTheDocument();
    expect(tg.getByText("+12")).toBeInTheDocument();

    // A whole pile only repeats the pool's name and stays out of the accessibility tree.
    render(board({ tacticalCC: 3 }));
    const small = screen.getAllByRole("group", { name: "Tactic pool: 3 command tokens" })[0];
    expect(within(small).queryByRole("img", { name: /more of/ })).not.toBeInTheDocument();
  });

  it("gives the faction's own tokens a named shelf with their number, and none to a faction without them (T-0925)", () => {
    const { rerender } = render(board({ breachTokensReinf: 7, ghostWormholesReinf: ["creussalpha", "creussbeta"] }));
    const shelf = (name: string) => screen.queryByRole("group", { name });
    expect(shelf("Breach tokens")).toHaveTextContent("7 not on the board");
    expect(shelf("Wormhole tokens")).toHaveTextContent("2 not on the board");
    expect(within(shelf("Wormhole tokens")!).getAllByRole("img").map((img) => img.getAttribute("alt"))).toEqual([
      "creussalpha Token", "creussbeta Token",
    ]);
    expect(shelf("Sleeper tokens")).toBeNull();
    rerender(board());
    expect(shelf("Breach tokens")).toBeNull();
  });

  it("shows how many can be built as a small chip on each unit box", () => {
    render(board({ resources: 6, tg: 0, planets: [] }));
    const sheet = within(screen.getByRole("region", { name: /faction sheet$/ }));
    const chip = (unitName: RegExp) =>
      within(sheet.getByRole("article", { name: unitName })).getByRole("button", {
        name: /build|produces/i,
      });
    // Fleet pool 4 already holds 4 ships at the only dock: ships are blocked, fighters are not.
    expect(chip(/^Dreadnought/)).toHaveTextContent(/^Build 0$/);
    expect(chip(/^Dreadnought/)).toHaveAccessibleName("Can't build: fleet pool full (4/4)");
    expect(chip(/^Fighter/)).toHaveTextContent(/^Build 5$/);
    expect(chip(/^Space Dock/)).toHaveTextContent(/^Makes 5$/);
  });

  it("explains the chip on keyboard focus, without opening the unit card", async () => {
    const user = userEvent.setup();
    render(board({ resources: 6, tg: 0, planets: [] }));
    const box = within(screen.getByRole("article", { name: /^Fighter/ }));
    const chip = box.getByRole("button", { name: /^Can build 5/ });
    const unitButton = box.getByRole("button", { name: /^Fighter/ });
    expect(screen.queryByText(/Right now you could build up to 5/)).not.toBeInTheDocument();
    unitButton.focus();
    await user.tab();
    expect(chip).toHaveFocus();
    expect(await screen.findByText(/Right now you could build up to 5/)).toBeInTheDocument();
    expect(unitButton).toHaveAttribute("aria-expanded", "false");
  });

  it("leaves the production lines out without board data", () => {
    render(<PlayerBoard player={muaat()} />);
    expect(screen.queryByText(/^(Build|Makes) /)).not.toBeInTheDocument();
  });
});

describe("productionTips", () => {
  const empire = (patch: Partial<PlayerData> = {}, tiles: Record<string, Tile> = HOME) =>
    empireStats(muaat(patch), tiles);
  const option = (e: ReturnType<typeof empire>, id: string) => e.build.find((b) => b.asyncId === id)!;

  it("names the limit when the unit can be built", () => {
    const e = empire({ resources: 2, tg: 0, planets: [] });
    expect(unitProductionTip(option(e, "ff"), e)).toMatchObject({
      tone: "ok",
      title: "Can build 4",
      reason: "2 resources to spend",
    });
  });

  it("says why a unit cannot be built", () => {
    const poor = empire({ resources: 0, tg: 1, planets: [] });
    expect(unitProductionTip(option(poor, "dn"), poor)).toMatchObject({
      tone: "blocked",
      title: "Can't afford",
      reason: "costs 4 · you have 1",
    });
    const noDock = empire({ resources: 9 }, {});
    expect(unitProductionTip(option(noDock, "ff"), noDock).reason).toBe("no space dock on the board");
    expect(dockProductionTip(noDock).tone).toBe("blocked");
  });

  it("lists every system with PRODUCTION, best first", () => {
    const tiles = {
      ...HOME,
      "101": { position: "101", unitsByFaction: { muaat: [{ entityId: "sd", entityType: "unit", count: 1 }] }, planets: {}, productionByColor: { red: 2 } } as unknown as Tile,
    };
    const tip = dockProductionTip(empire({}, tiles));
    expect(tip).toMatchObject({ title: "Produces up to 5", reason: "in Muaat · +1 system" });
    expect(tip.detail).toContain("System 101 2");
  });
});
