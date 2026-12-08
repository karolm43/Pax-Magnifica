/*
 * Imperial (T-0211): when a PAX law blocks the Mecatol Rex victory point the window must not
 * promise the point and must say the secret objective is drawn instead. The official text
 * (controlled Mecatol without the law, or no Mecatol at all) stays unchanged.
 */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { StrategyPrompt } from "../strategyPrompt";
import { ImperialPrimary } from "./Imperial";

const shell = { hue: "#752b90", initiative: 8, title: "Imperial" };

function prompt(options: Record<string, unknown>): StrategyPrompt {
  return { kind: "primary", initiative: 8, step: "score_and_draw", draft: {}, options };
}

const base = {
  over_limit: false,
  home_controlled: true,
  unscored: [],
  secret_deck: 4,
  public_options: [],
};

const renderPrimary = (options: Record<string, unknown>) =>
  render(
    <ImperialPrimary
      prompt={prompt({ ...base, ...options })}
      shell={shell}
      owner={undefined}
      players={[]}
      table={{ seating: [], speaker: null }}
      busy={false}
      submit={vi.fn()}
    />,
  );

afterEach(cleanup);

describe("Imperial primary - blocked Mecatol Rex point (PAX)", () => {
  it("does not promise the point and names the law plus the secret objective draw", () => {
    renderPrimary({ mecatol: true, mecatolVPBlocked: true, will_draw: true });

    expect(screen.queryByText(/gain 1 victory point/)).toBeNull();
    expect(screen.getByText(/a law in play blocks/)).toBeTruthy();
    expect(screen.getByText(/draw 1 secret objective/)).toBeTruthy();
    // T-0217: the blocked point is its own calm notice, not part of the hint sentence.
    const notice = screen.getByRole("note", { name: "Mecatol Rex point blocked" });
    expect(notice.textContent).toMatch(/a law in play blocks/);
  });

  it("keeps the official text when Mecatol Rex is controlled and no law blocks it", () => {
    renderPrimary({ mecatol: true, mecatolVPBlocked: false, will_draw: false });

    expect(screen.getByText(/gain 1 victory point/)).toBeTruthy();
    expect(screen.queryByText(/draw 1 secret objective/)).toBeNull();
    expect(screen.queryByText(/a law in play blocks/)).toBeNull();
  });

  it("keeps the official text when the player does not control Mecatol Rex", () => {
    renderPrimary({ mecatol: false, will_draw: true });

    expect(screen.getByText(/do not control Mecatol Rex/)).toBeTruthy();
    expect(screen.getByText(/draw 1 secret objective/)).toBeTruthy();
    expect(screen.queryByText(/gain 1 victory point/)).toBeNull();
  });
});
