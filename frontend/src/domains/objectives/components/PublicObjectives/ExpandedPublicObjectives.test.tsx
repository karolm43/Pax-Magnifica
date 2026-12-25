import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { LawInPlay, Objective, Objectives, PlayerData } from "@/entities/data/types";
import ExpandedPublicObjectives from "./ExpandedPublicObjectives";

const SEATS = ["sol", "hacan", "letnev"].map((faction) => ({ faction, color: "red" }) as unknown as PlayerData);

const cards = (stage: string, count: number, open: number) =>
  Array.from({ length: count }, (_, i) => ({
    key: `${stage}-${i}`, name: `${stage} card ${i}`, pointValue: 1, revealed: i < open, scoredFactions: [], peekingFactions: [],
    multiScoring: false, hasRedTape: false, progressThreshold: 0, factionProgress: {},
  })) as Objective[];

function show({ open1 = 2, open2 = 0, other = 2, laws = 0 }) {
  const objectives = {
    stage1Objectives: cards("one", 5, open1), stage2Objectives: cards("two", 5, open2), customObjectives: cards("other", other, other), allObjectives: [],
  } as Objectives;
  const lawsInPlay = Array.from({ length: laws }, (_, i) => ({ id: `law-${i}`, name: `Law ${i}` })) as LawInPlay[];
  render(<ExpandedPublicObjectives objectives={objectives} playerData={SEATS} lawsInPlay={lawsInPlay} />);
}

const box = (name: string) => screen.getByRole("group", { name });
/** Open cards and face-down places of a stage. */
const places = (name: string) =>
  [within(box(name)).queryAllByRole("button").length, within(box(name)).queryAllByText("Face down").length];
/** How many columns the laws ask for (`PublicObjectives.module.css` lays them out). */
const lawColumns = () => screen.getByRole("button", { name: /^Law 0/ }).parentElement!.style.getPropertyValue("--law-columns");

describe("the boxes under the map (T-0925)", () => {
  it.each([[2, 0], [5, 2], [5, 5]])("keeps five places in both stages with %i and %i cards open", (open1, open2) => {
    show({ open1, open2 });
    expect(places("Stage I")).toEqual([open1, 5 - open1]);
    expect(places("Stage II")).toEqual([open2, 5 - open2]);
  });

  it("keeps the box of the laws without a law, and without other points beside it", () => {
    show({ other: 0 });
    expect(within(box("Laws in play")).getByText("No laws in play")).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Other points" })).toBeNull();
  });

  it.each([
    { laws: 1, other: 0, columns: "1" },
    { laws: 2, other: 2, columns: "1" },
    { laws: 3, other: 2, columns: "2" },
    { laws: 6, other: 2, columns: "3" },
    { laws: 6, other: 7, columns: "1" },
    { laws: 9, other: 2, columns: "3" },
  ])("lays $laws laws beside $other other points in $columns column(s)", ({ laws, other, columns }) => {
    show({ laws, other });
    expect(within(box("Laws in play")).getAllByRole("button")).toHaveLength(laws);
    expect(lawColumns()).toBe(columns);
  });
});
