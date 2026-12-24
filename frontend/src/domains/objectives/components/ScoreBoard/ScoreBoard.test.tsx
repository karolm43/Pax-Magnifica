import { StrictMode } from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Objective, PlayerData, ScoreBreakdownEntry } from "@/entities/data/types";
import { secretObjectives } from "@/entities/data/secretObjectives";
import type { GameData } from "@/entities/game/types";
import { useTechTableStore } from "@/domains/technology/techTableStore";
import { GameDataContext } from "@/state/GameContextProvider";
import ScoreBoard from "./ScoreBoard";

vi.mock("@/domains/game-shell/components/CardPool", () => ({ CardPool: () => null }));

const seat = (faction: string, totalVps: number, over: Partial<PlayerData> = {}) =>
  ({ faction, color: "red", totalVps, scs: [], exhaustedSCs: [], secretsScored: {}, active: false, passed: false, ...over }) as unknown as PlayerData;

const objective = (key: string, name: string, over: Partial<Objective> = {}): Objective => ({
  key, name, pointValue: 1, revealed: true, scoredFactions: [], peekingFactions: [], multiScoring: false, hasRedTape: false,
  progressThreshold: 0, factionProgress: {}, ...over,
});
const point = (over: Partial<ScoreBreakdownEntry>): ScoreBreakdownEntry =>
  ({ type: "PO_1", description: "", state: "SCORED", losable: false, pointValue: 1, ...over });

type Table = { vpsToWin?: number; stage1?: Objective[]; stage2?: Objective[]; other?: Objective[]; points?: Record<string, ScoreBreakdownEntry[]> };
function show(playerData: PlayerData[], { vpsToWin = 10, stage1 = [], stage2 = [], other = [], points = {} }: Table = {}) {
  const game = {
    playerData, vpsToWin, gameRound: 4, lawsInPlay: [], strategyCards: [], cardPool: {},
    objectives: { stage1Objectives: stage1, stage2Objectives: stage2, customObjectives: other, allObjectives: [] },
    playerScoreBreakdowns: Object.fromEntries(Object.entries(points).map(([faction, entries]) => [faction, { entries }])),
  } as unknown as GameData;
  render(
    <StrictMode>
      <GameDataContext.Provider value={game}><ScoreBoard /></GameDataContext.Provider>
    </StrictMode>,
  );
}

const panel = (name: string | RegExp) => within(screen.getByRole("region", { name }));
const race = () => panel(/^First to/).getAllByRole("listitem");
/** The total under each face of the ledger, column by column. */
const totals = () => panel(/^Where the points/).getAllByRole("img", { name: /victory points$/ }).map((el) => el.getAttribute("aria-label"));
/** What each seat has from one source, by the words on the cell. */
const cell = (title: string | RegExp) => panel(/^Where the points/).queryAllByTitle(title);

beforeEach(() => useTechTableStore.setState({ open: false, selected: null, hosts: 0 }));

describe("the Objectives page (T-0880)", () => {
  it.each([3, 8])("gives each of %i players a row in the race and a column in the ledger, by initiative", (n) => {
    const factions = ["sol", "hacan", "letnev", "saar", "xxcha", "yin", "winnu", "muaat"].slice(0, n);
    show(factions.map((f, i) => seat(f, i, { scs: [n - i] })));
    expect(race()).toHaveLength(n);
    expect(race()[0]).toHaveTextContent(n === 3 ? /^Letnev/ : /^Muaat/);
    expect(race()[n - 1]).toHaveTextContent(/^Sol/);
    expect(totals()).toHaveLength(n);
    expect(totals()[n - 1]).toBe("Sol: 0 victory points");
  });

  it("marks every leader of a tie, and nobody while all have nothing", () => {
    show([seat("sol", 5), seat("hacan", 5), seat("yin", 2)]);
    const leads = [...document.querySelectorAll("li [data-leads]")];
    expect(leads.map((el) => el.closest("li")!.textContent)).toEqual([expect.stringMatching(/^Sol/), expect.stringMatching(/^Hacan/)]);
  });

  it("marks no leader at zero points", () => {
    show([seat("sol", 0), seat("hacan", 0)]);
    expect(document.querySelector("[data-leads]")).toBeNull();
  });

  it("runs the race to 14 points and marks the winning space", () => {
    show([seat("sol", 12)], { vpsToWin: 14 });
    expect(screen.getByRole("region", { name: /^First to 14 points/ })).toBeVisible();
    const win = document.querySelectorAll("[data-win]");
    expect([...win].map((el) => el.textContent)).toEqual(["14"]);
  });

  it("counts lost points against a player and shows them as lost", () => {
    show([seat("sol", -1), seat("hacan", 1)], {
      other: [objective("mutiny", "Mutiny", { factionPoints: { sol: -1, hacan: 1 }, scoredFactions: ["hacan"] })],
    });
    expect(totals()).toEqual(["Sol: -1 victory points", "Hacan: 1 victory points"]);
    expect(cell(/lost 1 point$/)).toHaveLength(1);
    expect(cell("Sol: -1 from other points")).toHaveLength(1);
    expect(screen.queryByText("Score changed by hand")).toBeNull();
  });

  it("explains points changed by hand in a line of their own, so every column adds up", () => {
    show([seat("sol", 3, { secretsScored: { a: 1 } }), seat("hacan", 1)], {
      stage1: [objective("s1", "First", { scoredFactions: ["sol", "hacan"] })],
      stage2: [objective("s2", "Second", { pointValue: 2, scoredFactions: ["hacan"] })],
    });
    expect(panel(/^Where the points/).getByText("Score changed by hand")).toBeVisible();
    // Sol: 1 + 1 secret + 1 by hand = 3. Hacan: 1 + 2 - 2 by hand = 1.
    expect(cell("Sol: 1 from other points")).toHaveLength(1);
    expect(cell("Hacan: -2 from other points")).toHaveLength(1);
  });

  // `make_secret_public` + `web_points._scored_entries`: the card leaves the scored secrets, stands in neither stage
  // list, and each player who scored it has a PO_1 entry with its name.
  const leaked = point({ description: "Destroy Their Greatest Ship", objectiveKey: "dtgs" });

  it("names a scored secret that Classified Document Leaks made public, for everyone who scored it", () => {
    show([seat("sol", 2), seat("hacan", 1), seat("yin", 0)], {
      stage1: [objective("s1", "First", { scoredFactions: ["sol"] })],
      points: { sol: [point({ description: "First", objectiveKey: "s1" }), leaked], hacan: [leaked], yin: [{ ...leaked, state: "POTENTIAL" }] },
    });
    expect(panel(/^Where the points/).getAllByText("Destroy Their Greatest Ship")).toHaveLength(1);
    expect(panel(/^Where the points/).getAllByText("First")).toHaveLength(1);
    expect(cell(/: 1 from other points$/).map((el) => el.title)).toEqual(["Sol: 1 from other points", "Hacan: 1 from other points"]);
    expect(cell("Yin: 0 from other points")).toHaveLength(1);
    expect(screen.queryByText("Score changed by hand")).toBeNull();
  });

  it("leaves only the points without a source by hand, beside a secret made public", () => {
    show([seat("sol", 3), seat("hacan", 0)], {
      points: { sol: [leaked, point({ type: "OTHER", description: "Points without a recorded source" }), point({ type: "OTHER", description: "Points without a recorded source" })] },
    });
    const row = (name: string) => within(panel(/^Where the points/).getByText(name).closest<HTMLElement>("[data-static]")!);
    expect(row("Destroy Their Greatest Ship").getByTitle(/scored$/)).toBeVisible();
    expect(row("Score changed by hand").getByTitle(/scored 2 times$/)).toBeVisible();
  });

  it("says who is one point from victory", () => {
    show([seat("sol", 13), seat("hacan", 12)], { vpsToWin: 14 });
    const points = panel(/^First to/).getAllByRole("img", { name: /victory points/ });
    expect(points.map((el) => el.getAttribute("aria-label"))).toEqual(["13 victory points, in the lead, one point from victory", "12 victory points"]);
    expect(points[0]).toHaveAttribute("title", "13 victory points: in the lead, one point from victory");
  });

  it("has no line for hand-changed points when the sources explain the score", () => {
    show([seat("sol", 1)], { stage1: [objective("s1", "First", { scoredFactions: ["sol"] })] });
    expect(screen.queryByText("Score changed by hand")).toBeNull();
    expect(screen.queryByText("Other points")).toBeNull();
  });

  it("tells of others' secret objectives only how many are scored, and never the state of one in hand", () => {
    show([seat("sol", 0), seat("hacan", 1, { secretsScored: { sai: 1 }, knownUnscoredSecrets: { dtd: 1 } })], {
      // The projection sends an unscored secret of another seat (and of every seat to an observer) without its name.
      points: { hacan: [point({ type: "SECRET" }), point({ type: "SECRET", state: "POTENTIAL", description: "Drawn Secret", currentProgress: 1, totalProgress: 3 })] },
    });
    expect(cell("Hacan: 1 from secret objectives")).toHaveLength(1);
    // Not even when the page is given the card in hand by name.
    for (const id of ["sai", "dtd"]) {
      const { name, text } = secretObjectives.find((card) => card.alias === id)!;
      for (const words of [id, name, text]) expect(document.body).not.toHaveTextContent(words);
    }
    const [, inHand] = panel(/^First to/).getAllByLabelText(/^Secret objective:/);
    expect(inHand).toHaveAccessibleName("Secret objective: possible");
    expect(inHand).not.toHaveTextContent(/\d/);
  });

  it("keeps face-down objectives nameless", () => {
    show([seat("sol", 0)], { stage1: [objective("open", "Open one"), objective("down", "Not yet seen", { revealed: false })] });
    expect(panel(/^Where the points/).getByText("Face down")).toBeVisible();
    expect(screen.queryByText("Not yet seen")).toBeNull();
  });

  it("says who acts, who is next and who passed", () => {
    show([seat("sol", 0, { active: true, scs: [1] }), seat("hacan", 0, { passed: true, scs: [2] }), seat("yin", 0, { scs: [3] })]);
    expect(race().map((li) => li.getAttribute("data-state"))).toEqual(["active", "passed", "next"]);
  });

  it("leads to the technologies of the whole table", () => {
    show([seat("sol", 0)]);
    fireEvent.click(screen.getByRole("button", { name: "See every technology and who has it" }));
    expect(useTechTableStore.getState().open).toBe(true);
  });
});
