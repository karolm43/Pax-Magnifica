/*
 * The host-only Milty preview (R44.5d, T-0535) with a mocked generate API:
 * slices render with values, reroll-one sends `reroll: "slice"` + index and
 * replaces only that card, reroll-factions swaps the pool, accept fires once
 * and locks the rerolls, and a 422 message shows without changing anything.
 */
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import {
  MILTY_DEFAULTS,
  type MiltyGenerateRequest,
  type MiltyProposal,
  type MiltySliceView,
} from "./miltySettings";
import { MiltyPreview } from "./MiltyPreview";

const FACTIONS = [
  { id: "sol", name: "The Federation of Sol" },
  { id: "hacan", name: "The Emirates of Hacan" },
  { id: "nekro", name: "The Nekro Virus" },
] as unknown as readonly FactionInfo[];

function slice(tiles: string[], value: number): MiltySliceView {
  return {
    tiles,
    value,
    breakdown: [
      { label: "optimal", amount: value },
      { label: "equidistant", amount: 0 },
    ],
    optimal: { resources: 5, influence: 4, flex: 2 },
    features: {
      alpha: 1,
      beta: 0,
      otherWormholes: [],
      legendary: ["Hope's End"],
      techSpecialties: ["CYBERNETIC", "CYBERNETIC", "PROPULSION"],
      anomalies: ["ASTEROID_FIELD", "nebula"],
    },
  };
}

function proposal(overrides: Partial<MiltyProposal> = {}): MiltyProposal {
  return {
    slices: [
      slice(["101", "102", "103", "104", "105"], 11),
      slice(["201", "202", "203", "204", "205"], 12),
    ],
    factions: ["sol", "hacan"],
    maxSliceCount: 11,
    seed: 1,
    ...overrides,
  };
}

const CONFIG: MiltyGenerateRequest = {
  sliceCount: MILTY_DEFAULTS.sliceCount,
  factionCount: MILTY_DEFAULTS.factionCount,
  bans: MILTY_DEFAULTS.bans,
  sliceSettings: MILTY_DEFAULTS.sliceSettings,
  pax: false,
  factionPool: null,
};

function renderPreview(
  onGenerate: (request: MiltyGenerateRequest) => Promise<MiltyProposal>,
  onAccept: (proposal: MiltyProposal) => Promise<void> = vi.fn(() => Promise.resolve()),
  onBack = vi.fn(),
) {
  render(
    <MiltyPreview
      config={CONFIG}
      initialProposal={proposal()}
      factions={FACTIONS}
      onGenerate={onGenerate}
      onAccept={onAccept}
      onBack={onBack}
    />,
  );
  return { onAccept, onBack };
}

describe("MiltyPreview", () => {
  it("renders the slices with value, optimal R/I/F and features, plus the faction pool", () => {
    renderPreview(() => Promise.resolve(proposal()));
    expect(screen.getByRole("region", { name: "Milty draft preview" })).toBeTruthy();
    expect(screen.getByText("Slice A")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Value 11.0" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Value 12.0" })).toBeTruthy();
    const card = within(screen.getByRole("article", { name: "Slice B" }));
    const optimal = card.getByRole("group", { name: "Optimal" });
    expect(optimal).toHaveTextContent("(11)");
    for (const name of ["Resources 5", "Influence 4", "Flex 2"]) {
      expect(within(optimal).getByRole("img", { name })).toHaveTextContent(name.slice(-1));
    }
    expect(screen.getAllByRole("img", { name: "Alpha wormhole" })).toHaveLength(2);
    expect(screen.getAllByRole("img", { name: /Legendary: Hope's End/ })).toHaveLength(2);
    // T-0537 attempt 2: wire ids render as readable labels, specialties deduped with a count.
    for (const name of ["Cybernetic ×2", "Propulsion", "Asteroid field", "Nebula"]) {
      expect(screen.getAllByRole("img", { name })).toHaveLength(2);
    }
    expect(screen.queryByText(/ASTEROID_FIELD|CYBERNETIC|PROPULSION/)).toBeNull();
    expect(screen.getByRole("button", { name: "The Federation of Sol" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Accept and open lobby" })).toBeTruthy();
  });

  it("shows distinct anomaly artwork and counts repeated features", async () => {
    const changed = slice(["19", "20", "21", "22", "23"], 9);
    changed.features.anomalies = ["GRAVITY_RIFT", "SUPERNOVA", "NEBULA", "ENTROPIC_SCAR", "ASTEROID_FIELD", "nebula"];
    changed.features.beta = 2;
    renderPreview(() => Promise.resolve(proposal({ slices: [changed] })));
    await userEvent.click(screen.getByRole("button", { name: "Reroll all slices" }));
    expect(await screen.findByRole("img", { name: "Beta wormhole ×2" })).toHaveTextContent("2");
    const artwork = ["Gravity rift", "Supernova", "Nebula ×2", "Entropic scar", "Asteroid field"].map(name => {
      const feature = screen.getByRole("img", { name });
      return feature.querySelector("svg")?.innerHTML;
    });
    expect(artwork.every(Boolean)).toBe(true);
    expect(new Set(artwork).size).toBe(5);
  });

  it("rerolling one slice sends reroll slice + index and replaces only that card", async () => {
    const changed = proposal({
      slices: [
        slice(["101", "102", "103", "104", "105"], 11),
        slice(["301", "302", "303", "304", "305"], 9),
      ],
    });
    const onGenerate = vi.fn((_request: MiltyGenerateRequest) => Promise.resolve(changed));
    renderPreview(onGenerate);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Reroll slice B" }));

    expect(onGenerate).toHaveBeenCalledTimes(1);
    const request = onGenerate.mock.calls[0]?.[0];
    expect(request?.reroll).toBe("slice");
    expect(request?.index).toBe(1);
    expect(request?.sliceCount).toBe(7);
    expect(request?.slices?.[0]).toEqual(["101", "102", "103", "104", "105"]);

    await screen.findByRole("button", { name: "Value 9.0" });
    // Slice A is untouched.
    expect(screen.getByRole("button", { name: "Value 11.0" })).toBeTruthy();
  });

  it("reroll factions swaps only the faction pool", async () => {
    const onGenerate = vi.fn((_request: MiltyGenerateRequest) => Promise.resolve(proposal({ factions: ["nekro", "sol"] })));
    renderPreview(onGenerate);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Reroll factions" }));

    expect(onGenerate.mock.calls[0][0]).toMatchObject({ reroll: "factions" });
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "The Nekro Virus" })).toBeTruthy(),
    );
    expect(screen.queryByRole("button", { name: "The Emirates of Hacan" })).toBeNull();
    expect(screen.getByRole("button", { name: "Value 11.0" })).toBeTruthy();
  });

  it("reroll all slices requests a full redraw", async () => {
    const onGenerate = vi.fn((_request: MiltyGenerateRequest) =>
      Promise.resolve(proposal({ slices: [slice(["401", "402", "403", "404", "405"], 10)] })),
    );
    renderPreview(onGenerate);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Reroll all slices" }));
    expect(onGenerate.mock.calls[0][0]).toMatchObject({ reroll: "all" });
    await screen.findByRole("button", { name: "Value 10.0" });
  });

  it("accept fires exactly once, hands over the current proposal and locks rerolls", async () => {
    let resolveAccept!: () => void;
    const onAccept = vi.fn(
      (_proposal: MiltyProposal) =>
        new Promise<void>((resolve) => { resolveAccept = resolve; }),
    );
    renderPreview(() => Promise.resolve(proposal()), onAccept);
    const user = userEvent.setup();
    const accept = screen.getByRole("button", { name: "Accept and open lobby" });

    await user.click(accept);
    await user.click(accept);
    expect(onAccept).toHaveBeenCalledTimes(1);
    expect(onAccept.mock.calls[0]?.[0].slices.map((s: MiltySliceView) => s.tiles)).toEqual([
      ["101", "102", "103", "104", "105"],
      ["201", "202", "203", "204", "205"],
    ]);
    // Locked while accepting — and after: no reroll is possible any more.
    expect(screen.getByRole("button", { name: "Reroll all slices" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Reroll slice A" })).toBeDisabled();
    resolveAccept();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Reroll all slices" })).toBeDisabled(),
    );
  });

  it("a 422 shows its message and changes nothing", async () => {
    const onGenerate = vi.fn((_request: MiltyGenerateRequest) =>
      Promise.reject(new Error("No valid slices with these settings - loosen the limits.")),
    );
    renderPreview(onGenerate);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Reroll all slices" }));

    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent(/No valid slices/),
    );
    expect(screen.getByRole("button", { name: "Value 11.0" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Value 12.0" })).toBeTruthy();
  });

  it("Back returns to the creator without accepting", async () => {
    const { onAccept, onBack } = renderPreview(() => Promise.resolve(proposal()));
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Back to the creator" }));
    expect(onBack).toHaveBeenCalledTimes(1);
    expect(onAccept).not.toHaveBeenCalled();
  });
});
