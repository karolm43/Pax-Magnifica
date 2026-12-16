import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ObjectiveSpend } from "@/entities/data/types";
import { useAppStore } from "@/state/appStore";
import { ObjectiveSpendForm } from "./ObjectiveSpendForm";

/** PAX Diversify Research: exhaust 3 different traits + 1 other specialty planet. */
function diversify(over: Partial<ObjectiveSpend> = {}): ObjectiveSpend {
  return {
    kind: "planet_traits",
    goal: 4,
    tradeGoods: 0,
    planets: {
      tiamat: { traits: ["cultural"], specialty: false },
      hercalor: { traits: ["industrial"], specialty: false },
      lazulrex: { traits: ["industrial", "cultural"], specialty: false },
      jord: { traits: [], specialty: true },
    },
    suggested: { planets: ["tiamat", "hercalor", "lazulrex"] },
    ...over,
  };
}

const pick = () => useAppStore.getState().mapPick;

/** A click on a highlighted planet on the map (the map layer calls exactly this). */
function clickOnMap(planet: string) {
  const current = pick();
  expect(current?.planets).toContain(planet);
  act(() => current?.onPick(planet, "planet"));
}

afterEach(() => act(() => useAppStore.setState({ mapPicks: [], mapPick: null })));

describe("ObjectiveSpendForm - planet_traits (PAX Diversify Research)", () => {
  it("does not fall into the fragment picker and lists the planets with their traits", () => {
    render(<ObjectiveSpendForm spend={diversify()} busy={false} onConfirm={() => {}} />);
    expect(screen.queryByText(/Purge 4 relic fragments/)).toBeNull();
    expect(screen.getByText(/Exhaust 4 planets/)).toBeInTheDocument();
    expect(screen.getByText(/3\/4/)).toBeInTheDocument();
    expect(screen.getByText("Hercalor")).toBeInTheDocument();
    expect(screen.getByText("industrial, cultural")).toBeInTheDocument();
  });

  it("picks the planets on the map, as every other map window", () => {
    const onConfirm = vi.fn();
    render(<ObjectiveSpendForm spend={diversify()} busy={false} onConfirm={onConfirm} />);
    // The map highlights exactly the controlled ready planets from the spend spec.
    expect(pick()?.planets).toEqual(["tiamat", "hercalor", "lazulrex", "jord"]);

    clickOnMap("tiamat"); // deselect
    expect(screen.getByText(/2\/4/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Pay and score/ })).toBeDisabled();

    clickOnMap("jord"); // 3 picked
    clickOnMap("tiamat"); // back to 4
    expect(screen.getByText(/4\/4/)).toBeInTheDocument();
    expect(screen.getByText(/Picked: .*Jord.*Tiamat/)).toBeInTheDocument();
  });

  it("confirms the four picked planets in the API body", () => {
    const onConfirm = vi.fn();
    render(<ObjectiveSpendForm spend={diversify()} busy={false} onConfirm={onConfirm} />);
    clickOnMap("jord");
    expect(screen.getByText(/4\/4/)).toBeInTheDocument();
    act(() => screen.getByRole("button", { name: /Pay and score/ }).click());
    expect(onConfirm).toHaveBeenCalledWith({
      planets: ["tiamat", "hercalor", "lazulrex", "jord"],
    });
  });
});


describe("ObjectiveSpendForm - fragments_planet (PAX Destroy Heretical Works)", () => {
  const dhw = (): ObjectiveSpend => ({
    kind: "fragments_planet",
    goal: 3,
    tradeGoods: 0,
    fragments: ["crf1", "hrf1", "irf1"],
    planets: {
      centauri: { traits: ["cultural"], specialty: false },
      wellon: { traits: ["industrial"], specialty: true },
    },
    suggested: { fragments: ["crf1", "hrf1"], planets: ["centauri"] },
  });

  it("picks fragments and a single planet on the map, then sends both", () => {
    const onConfirm = vi.fn();
    render(<ObjectiveSpendForm spend={dhw()} busy={false} onConfirm={onConfirm} />);
    expect(screen.getByText(/Purge 2 relic fragments/)).toBeInTheDocument();
    expect(pick()?.planets).toEqual(["centauri", "wellon"]);
    expect(screen.getByText(/2\/2 fragments, 1\/1 planet/)).toBeInTheDocument();
    act(() => screen.getByRole("button", { name: /Pay and score/ }).click());
    expect(onConfirm).toHaveBeenCalledWith({
      fragments: ["crf1", "hrf1"],
      planets: ["centauri"],
    });
  });

  it("replaces the single map planet and refuses to pay with none", () => {
    render(<ObjectiveSpendForm spend={dhw()} busy={false} onConfirm={() => {}} />);
    clickOnMap("wellon");
    expect(screen.getByText(/Picked: Wellon/)).toBeInTheDocument();
    clickOnMap("wellon");
    expect(screen.getByText(/Nothing picked yet/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Pay and score/ })).toBeDisabled();
  });
});
