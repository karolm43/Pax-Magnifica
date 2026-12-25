import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { PromptPlayer, StrategyPrompt } from "../strategyPrompt";
import { TechnologyPrimary, TechnologySecondary } from "./Technology";

const owner: PromptPlayer = { discordId: "p1", color: "red", faction: "nekro" };
const shell = { hue: "#888", initiative: 7, title: "Technology" };

function replacedView(over: Record<string, unknown> = {}) {
  return {
    tree: [],
    cost: 4,
    planets: { p1: 4 },
    trade_goods: 0,
    trade_good_value: 1,
    replaced: { name: "Propagation", tokens: 3 },
    ...over,
  };
}

describe("Technology card replaced by Propagation (RULES.md 62.24)", () => {
  it("primary: gain tokens for free, then optionally 3 more for 6 - never the tree", () => {
    const submit = vi.fn();
    const prompt: StrategyPrompt = {
      kind: "primary",
      initiative: 7,
      step: "research",
      draft: {},
      options: replacedView({
        cost: 0,
        second: replacedView({ cost: 6, planets: { p1: 6 } }),
      }),
    };
    render(
      <TechnologyPrimary
        prompt={prompt}
        shell={shell}
        owner={owner}
        players={[owner]}
        table={{ seating: ["red"], speaker: "red" }}
        busy={false}
        submit={submit}
      />,
    );
    expect(screen.getByRole("heading", { name: "Gain 3 command tokens" })).toBeTruthy();
    expect(screen.getAllByText("Free")).toHaveLength(1);
    expect(screen.queryByRole("region", { name: "Technology tree" })).toBeNull();
    expect(screen.getByRole("button", { name: /Don't gain them/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Gain 3 command tokens/ }));
    expect(screen.getByRole("heading", { name: "Gain 3 more for 6 resources" })).toBeTruthy();
    expect(screen.queryByText("Cost 6 resources")).toBeNull();
    expect(screen.getByRole("button", { name: /Finish without it/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Gain 3 more command tokens/ }));
    expect(submit).toHaveBeenCalledWith({
      planets: [],
      trade_goods: 0,
      second: { planets: ["p1"], trade_goods: 0 },
    });
  });

  it("primary: finishing without a second sends its decline; declining the first declines both", () => {
    const submit = vi.fn();
    const prompt: StrategyPrompt = {
      kind: "primary",
      initiative: 7,
      step: "research",
      draft: {},
      options: replacedView({
        cost: 0,
        second: replacedView({ cost: 6, planets: { p1: 6 } }),
      }),
    };
    const { unmount } = render(
      <TechnologyPrimary
        prompt={prompt}
        shell={shell}
        owner={owner}
        players={[owner]}
        table={{ seating: ["red"], speaker: "red" }}
        busy={false}
        submit={submit}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Gain 3 command tokens/ }));
    fireEvent.click(screen.getByRole("button", { name: /Finish without it/ }));
    expect(submit).toHaveBeenCalledWith({
      planets: [],
      trade_goods: 0,
      second: { tech: null },
    });
    unmount();
    render(
      <TechnologyPrimary
        prompt={prompt}
        shell={shell}
        owner={owner}
        players={[owner]}
        table={{ seating: ["red"], speaker: "red" }}
        busy={false}
        submit={submit}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Don't gain them/ }));
    expect(submit).toHaveBeenLastCalledWith({ tech: null, second: { tech: null } });
  });

  it("Back keeps the first research's payment planets on the first stage", () => {
    const submit = vi.fn();
    const tree = {
      tree: [
        {
          id: "st",
          name: "Sarween Tools",
          color: "CYBERNETIC",
          unitUpgrade: false,
          faction: null,
          baseUpgrade: null,
          prerequisites: [],
          missing: {},
          status: "available",
        },
      ],
      cost: 4,
      planets: { jord: 4, darien: 4 },
      trade_goods: 0,
      trade_good_value: 1,
      second: {
        tree: [],
        cost: 6,
        planets: { jord: 4 },
        trade_goods: 0,
        trade_good_value: 1,
      },
    };
    const prompt: StrategyPrompt = {
      kind: "primary",
      initiative: 7,
      step: "research",
      draft: {},
      options: tree,
    };
    render(
      <QueryClientProvider client={new QueryClient()}>
        <TechnologyPrimary
          prompt={prompt}
          shell={shell}
          owner={owner}
          players={[owner]}
          table={{ seating: ["red"], speaker: "red" }}
          busy={false}
          submit={submit}
        />
      </QueryClientProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Sarween Tools - Can research" }));
    // Auto-pay chooses Darien (lexicographically first); switch to Jord before the second stage.
    fireEvent.click(screen.getByRole("button", { name: /Darien/ }));
    fireEvent.click(screen.getByRole("button", { name: /Jord/ }));
    fireEvent.click(screen.getByRole("button", { name: /Research Sarween Tools/ }));
    expect(screen.getByRole("button", { name: /Back/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Back/ }));
    fireEvent.click(screen.getByRole("button", { name: /Research Sarween Tools/ }));
    expect(submit).not.toHaveBeenCalled(); // the second stage opened again, not a submit
    fireEvent.click(screen.getByRole("button", { name: /Finish without a second/ }));
    expect(submit).toHaveBeenLastCalledWith({
      tech: "st",
      skips: [],
      planets: ["jord"],
      trade_goods: 0,
      second: { tech: null },
    });
  });

  it("secondary: pays 4 resources for 3 command tokens, naming Propagation", () => {
    const submit = vi.fn();
    const prompt: StrategyPrompt = {
      kind: "secondary",
      initiative: 7,
      step: null,
      draft: {},
      options: replacedView(),
    };
    render(
      <TechnologySecondary
        prompt={prompt}
        shell={shell}
        responder={owner}
        players={[owner]}
        busy={false}
        submit={submit}
        back={() => {}}
      />,
    );
    expect(
      screen.getByRole("heading", { name: "Gain 3 command tokens" }),
    ).toBeTruthy();
    expect(screen.getByText(/Secondary · 1 strategy token/)).toBeTruthy();
    expect(screen.getAllByText("Cost 4 resources")).toHaveLength(1);
    expect(screen.queryByRole("region", { name: "Technology tree" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Gain 3 command tokens/ }));
    expect(submit).toHaveBeenCalledWith({ planets: ["p1"], trade_goods: 0 });
  });
});
