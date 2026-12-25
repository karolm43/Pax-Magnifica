import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { getAbility } from "@/entities/lookup/abilities";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { getPlanetData } from "@/entities/lookup/planets";
import { getUnitData } from "@/entities/lookup/units";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "red", display_name: "Red", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

type EntryOverrides = Omit<Partial<Activity>, "facts"> & { facts?: unknown };

function activity(overrides: EntryOverrides): Activity {
  return {
    kind: "tactical",
    action: "component.use",
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 3,
    phase: "action",
    facts: [],
    ...overrides,
  } as unknown as Activity;
}

function renderHeadline(entry: Activity): HTMLElement {
  const view = describeActivity(entry, ctx);
  render(<h1 data-testid="headline">{view.headline}</h1>);
  return screen.getByTestId("headline");
}

describe("describeActivity — component.use names every known component", () => {
  it("names a faction ability from the catalog", () => {
    const headline = renderHeadline(
      activity({ subject: "laws_order", detail: "ability" }),
    );
    expect(headline).toHaveTextContent(`Red used ${getAbility("laws_order")!.name}`);
    expect(headline).not.toHaveTextContent("a component");
  });

  it("names a breakthrough from the catalog", () => {
    const headline = renderHeadline(
      activity({ subject: "cabalbt", detail: "breakthrough" }),
    );
    expect(headline).toHaveTextContent(new RegExp(`Red used ${getBreakthroughData("cabalbt")!.name}`, "i"));
    expect(headline).not.toHaveTextContent("a component");
  });

  it("names a unit from the catalog, never a raw id", () => {
    const headline = renderHeadline(
      activity({ subject: "empyrean_mech", detail: "unit" }),
    );
    expect(headline).toHaveTextContent(`Red used ${getUnitData("empyrean_mech")!.name}`);
    expect(headline).not.toHaveTextContent("empyrean_mech");
    expect(headline).not.toHaveTextContent("a component");
  });

  it("names a unit matched by lookup even without a kind, from its data entry", () => {
    const headline = renderHeadline(activity({ subject: "empyrean_mech", detail: null }));
    expect(headline).toHaveTextContent(`Red used ${getUnitData("empyrean_mech")!.name}`);
  });

  it("names a legendary planet ability for a planet:<id> component", () => {
    const headline = renderHeadline(
      activity({ subject: "planet:avernus", detail: null }),
    );
    expect(headline).toHaveTextContent(`Red used ${getPlanetData("avernus")!.legendaryAbilityName}`);
    expect(headline).not.toHaveTextContent("planet:avernus");
    expect(headline).not.toHaveTextContent("a component");
  });

  it("a legendary planet component ACTION names the ability (T-0768 contract)", () => {
    const headline = renderHeadline(
      activity({ action: "tactical.component", subject: "planet:avernus", detail: null }),
    );
    expect(headline).toHaveTextContent(`Red used ${getPlanetData("avernus")!.legendaryAbilityName}`);
    expect(headline).not.toHaveTextContent("a component");
  });
});
