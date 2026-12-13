/*
 * Imperial (PT-15 / T-0488): in a PAX game the public objectives listed for scoring show the
 * PAX (variant) name/text, not the official card text; without a variant the official text
 * stays.
 */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import type { StatusObjectiveOption } from "@/entities/data/types";
import type { StrategyPrompt } from "../strategyPrompt";
import { ImperialPrimary } from "./Imperial";

const shell = { hue: "#752b90", initiative: 8, title: "Imperial" };

const option: StatusObjectiveOption = {
  key: "corner",
  progress: null,
  threshold: 0,
  ready: false,
  manual: false,
  spend: null,
};

function renderPrimary() {
  const prompt: StrategyPrompt = {
    kind: "primary",
    initiative: 8,
    step: "score_and_draw",
    draft: {},
    options: {
      mecatol: false,
      will_draw: true,
      over_limit: false,
      home_controlled: true,
      unscored: [],
      secret_deck: 4,
      public_options: [option],
    },
  };
  return render(
    <ImperialPrimary
      prompt={prompt}
      shell={shell}
      owner={undefined}
      players={[]}
      table={{ seating: [], speaker: null }}
      busy={false}
      submit={vi.fn()}
    />,
  );
}

afterEach(() => {
  cleanup();
  setVariantData(null);
});

describe("Imperial primary - PAX public objective text (PT-15)", () => {
  it("shows the official text when no variant is loaded", () => {
    renderPrimary();
    expect(screen.getByText(/Control 4 planets that each have the same planet trait/)).toBeTruthy();
  });

  it("shows the PAX variant text and name in a PAX game", () => {
    setVariantData({
      variants: ["pax"],
      badges: {},
      entries: {
        public_objectives: {
          corner: {
            alias: "corner",
            name: "Corner the PAX Market",
            text: "PAX TEXT: control 3 planets sharing a trait.",
          },
        },
      },
      decks: {},
    });
    renderPrimary();
    expect(screen.getByText(/PAX TEXT: control 3 planets sharing a trait/)).toBeTruthy();
    expect(screen.getByText(/Corner the PAX Market/)).toBeTruthy();
    expect(screen.queryByText(/Control 4 planets that each have the same planet trait/)).toBeNull();
  });
});
