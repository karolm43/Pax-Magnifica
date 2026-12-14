/*
 * Leadership primary headline (T-0489, PT-20; R30.7): tokens are gained only up to the
 * number in reinforcements, so the headline must promise the capped gain - never the
 * uncapped base gain - and say when the cap bites.
 */
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { PromptPlayer, StrategyPrompt } from "../strategyPrompt";
import { LeadershipPrimary } from "./Leadership";

const owner: PromptPlayer = { discordId: "p1", color: "red", faction: "sol" };

function renderPrimary(baseGain: number, reinforcements: number) {
  const prompt: StrategyPrompt = {
    kind: "primary",
    initiative: 1,
    step: null,
    draft: {},
    options: {
      base_gain: baseGain,
      reinforcements,
      per_token: 3,
      planets: {},
      trade_goods: 0,
      commodities: 0,
      trade_good_value: 1,
    },
  };
  return render(
    <LeadershipPrimary
      prompt={prompt}
      shell={{ hue: "#888", initiative: 1, title: "Leadership" }}
      owner={owner}
      players={[owner]}
      table={{ seating: ["red"], speaker: "red" }}
      busy={false}
      submit={vi.fn()}
    />,
  );
}

describe("Leadership headline capped by reinforcements (PT-20)", () => {
  it("reinforcements 1, base gain 3 -> headline says up to 1, limited by reinforcements", () => {
    const { container } = renderPrimary(3, 1);
    expect(container.textContent).toContain("up to 1 command token");
    expect(container.textContent).toContain("(limited by your reinforcements)");
    expect(container.textContent).not.toContain("You gain 3 command tokens");
    // Capped: spending influence can gain no more tokens, so the headline
    // must not offer the per-token purchase.
    expect(container.textContent).not.toContain("1 more token for every 3");
  });

  it("reinforcements equal to the base gain -> capped headline, no per-token offer", () => {
    const { container } = renderPrimary(3, 3);
    expect(container.textContent).toContain("up to 3 command tokens");
    expect(container.textContent).toContain("(limited by your reinforcements)");
    expect(container.textContent).not.toContain("1 more token for every 3");
  });

  it("reinforcements above the base gain -> headline keeps the plain base gain", () => {
    const { container } = renderPrimary(3, 10);
    expect(container.textContent).toContain("You gain 3 command tokens");
    expect(container.textContent).not.toContain("up to 3 command tokens");
    expect(container.textContent).not.toContain("(limited by your reinforcements)");
    // Room left in reinforcements: the per-token offer stays.
    expect(container.textContent).toContain("1 more token for every 3");
  });
});
