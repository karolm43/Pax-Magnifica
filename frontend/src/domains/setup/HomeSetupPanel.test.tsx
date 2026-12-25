import { useState } from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { GameSetupHome } from "@/entities/data/types";
import {
  HomeSetupPanel,
  homeDraftFrom,
  validateHomeDraft,
  type HomeDraft,
} from "./HomeSetupPanel";

vi.mock("@/domains/player/components/PlanetCard", () => ({
  PlanetCard: ({ planetId }: { planetId: string }) => (
    <span data-planet={planetId}>{planetId}</span>
  ),
}));
vi.mock("@/shared/ui/Unit", () => ({
  Unit: ({ unitType }: { unitType: string }) => <span data-unit={unitType} />,
}));

const HOME: GameSetupHome = {
  planets: [
    { id: "jord", name: "Jord" },
    { id: "tequran", name: "Tequ'ran" },
  ],
  placement: {
    jord: { infantry: 2, mech: 0, pds: 1, spacedock: 1 },
    tequran: { infantry: 1, mech: 1, pds: 0, spacedock: 0 },
  },
  spaceOnly: ["carrier", "fighter"],
  placementKeys: ["infantry", "mech", "pds", "spacedock"],
  structureLimits: { pds: 2, spacedock: 1 },
  techOptions: ["amd", "gd"],
  techAmount: 1,
  techChosen: [],
  ready: false,
};

function Harness({
  home = HOME,
  spaceCounts,
}: {
  home?: GameSetupHome;
  spaceCounts?: Record<string, number>;
}) {
  const [draft, setDraft] = useState<HomeDraft>(() => homeDraftFrom(home));
  return (
    <HomeSetupPanel
      home={home}
      draft={draft}
      onChange={setDraft}
      faction="sol"
      color="red"
      spaceCounts={spaceCounts}
    />
  );
}

describe("HomeSetupPanel", () => {
  it("moves an infantry from one home planet to another", () => {
    render(<Harness />);

    expect(screen.getByLabelText("Infantry on Jord")).toHaveTextContent("2");
    expect(screen.getByLabelText("Infantry on Tequ'ran")).toHaveTextContent("1");

    fireEvent.click(
      screen.getByRole("button", { name: "Remove Infantry from Jord" }),
    );
    expect(screen.getByLabelText("Infantry on Jord")).toHaveTextContent("1");
    expect(screen.getByLabelText("Infantry on Tequ'ran")).toHaveTextContent("1");

    fireEvent.click(
      screen.getByRole("button", { name: "Add Infantry to Tequ'ran" }),
    );
    expect(screen.getByLabelText("Infantry on Tequ'ran")).toHaveTextContent("2");

    // Totals are whole again: no "still to place" problem.
    expect(screen.queryByText(/still to place/)).toBeNull();
  });

  it("blocks a second space dock on one planet", () => {
    render(<Harness />);

    expect(screen.getByLabelText("Space dock on Jord")).toHaveTextContent("1");
    fireEvent.click(
      screen.getByRole("button", { name: "Add Space dock to Jord" }),
    );

    expect(screen.getByLabelText("Space dock on Jord")).toHaveTextContent("1");
    expect(
      screen.getByRole("alert"),
    ).toHaveTextContent("Jord can hold at most 1 space dock.");
  });

  it("uses the PDS plural in the structure limit message", () => {
    const HOME_WITH_PDS: GameSetupHome = {
      ...HOME,
      placement: {
        jord: { infantry: 2, mech: 0, pds: 2, spacedock: 1 },
        tequran: { infantry: 1, mech: 1, pds: 0, spacedock: 0 },
      },
    };
    render(<Harness home={HOME_WITH_PDS} />);

    fireEvent.click(screen.getByRole("button", { name: "Add PDS to Jord" }));
    expect(screen.getByLabelText("PDS on Jord")).toHaveTextContent("2");
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Jord can hold at most 2 PDS.",
    );
  });

  it("shows the missing units problem and restores defaults on Reset to default", () => {
    render(<Harness />);

    fireEvent.click(
      screen.getByRole("button", { name: "Remove Infantry from Jord" }),
    );
    const problems = screen.getByRole("list", { name: "Setup problems" });
    expect(problems).toHaveTextContent("1 infantry still to place.");

    const pick = screen.getAllByRole("button", { name: /^Pick / })[0];
    fireEvent.click(pick);
    expect(pick).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(screen.getByRole("button", { name: "Reset to default" }));
    expect(screen.getByLabelText("Infantry on Jord")).toHaveTextContent("2");
    expect(pick).toHaveAttribute("aria-pressed", "false");
    expect(screen.queryByText(/still to place/)).toBeNull();
  });

  it("uses the unit keys and structure limits from web-data", () => {
    const custom: GameSetupHome = {
      ...HOME,
      placement: {
        jord: { infantry: 2, mech: 0, pds: 3, spacedock: 1 },
        tequran: { infantry: 1, mech: 1, pds: 0, spacedock: 0 },
      },
      placementKeys: ["infantry", "pds", "spacedock"],
      structureLimits: { pds: 3, spacedock: 1 },
      techAmount: 0,
    };
    render(<Harness home={custom} />);

    // Unit keys come from the payload: mech is not rendered.
    expect(screen.getByLabelText("PDS on Jord")).toHaveTextContent("3");
    expect(screen.queryByLabelText("Mech on Jord")).toBeNull();
    const jordGroup = screen.getByRole("group", { name: "Home planet Jord" });
    expect(within(jordGroup).getByText(/max 3/)).toBeInTheDocument();
    expect(validateHomeDraft(custom, homeDraftFrom(custom))).toEqual([]);

    fireEvent.click(screen.getByRole("button", { name: "Add PDS to Jord" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Jord can hold at most 3 PDS.",
    );
  });

  it("puts the starting fleet count beside each ship in space, and nothing when unknown (T-0924)", () => {
    const { unmount } = render(
      <Harness spaceCounts={{ carrier: 2, cruiser: 1, fighter: 2 }} />,
    );
    let ships = within(screen.getByRole("list", { name: "Ships in space" }));
    expect(ships.getByText("2 Carrier")).toBeInTheDocument();
    expect(ships.getByText("2 Fighter")).toBeInTheDocument();
    unmount();

    // No fleet data for a type (or no faction data at all): the type alone, no invented number.
    render(<Harness spaceCounts={{ carrier: 2 }} />);
    ships = within(screen.getByRole("list", { name: "Ships in space" }));
    expect(ships.getByText("2 Carrier")).toBeInTheDocument();
    expect(ships.getByText("Fighter")).toBeInTheDocument();
  });

  it("validates structure limits and starting technologies in the pure draft check", () => {
    const overDocks = {
      ...homeDraftFrom(HOME),
      placement: {
        ...homeDraftFrom(HOME).placement,
        jord: { infantry: 2, mech: 0, pds: 3, spacedock: 2 },
      },
    };
    const errors = validateHomeDraft(HOME, overDocks);
    expect(errors).toContain("Jord can hold at most 1 space dock.");
    expect(errors).toContain("Jord can hold at most 2 PDS.");

    const unchosenTech = homeDraftFrom(HOME);
    expect(validateHomeDraft(HOME, unchosenTech)).toContain(
      "Choose 1 starting technology — chosen 0 of 1.",
    );
    const chosenTech = { ...unchosenTech, tech: ["amd"] };
    expect(validateHomeDraft(HOME, chosenTech)).toEqual([]);
  });
});
