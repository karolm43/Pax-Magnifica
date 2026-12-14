/*
 * The host-only Milty preview (R44.5d, T-0535) with a mocked generate API:
 * slices render with values, reroll-one sends `reroll: "slice"` + index and
 * replaces only that card, reroll-factions swaps the pool, accept fires once
 * and locks the rerolls, and a 422 message shows without changing anything.
 */
import { render, screen, waitFor } from "@testing-library/react";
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
    expect(screen.getByText("Value 11")).toBeTruthy();
    expect(screen.getByText("Value 12")).toBeTruthy();
    // T-0537: optimal R/I/F render as three pills (one text node each).
    expect(screen.getAllByText("R 5").length).toBe(2);
    expect(screen.getAllByText("I 4").length).toBe(2);
    expect(screen.getAllByText("F 2").length).toBe(2);
    expect(screen.getAllByText(/α wormhole/).length).toBeGreaterThan(0);
    // Feature chips carry their kind for the colour-coding.
    expect(screen.getAllByText(/α wormhole/)[0]?.dataset.feature).toBe("wormhole");
    expect(screen.getAllByText(/Legendary: Hope's End/)[0]?.dataset.feature).toBe("legendary");
    expect(screen.getAllByText(/Legendary: Hope's End/).length).toBeGreaterThan(0);
    // T-0537 attempt 2: wire ids render as readable labels, specialties deduped with a count.
    expect(screen.getAllByText("Cybernetic ×2").length).toBe(2);
    expect(screen.getAllByText("Propulsion").length).toBe(2);
    expect(screen.getAllByText("Asteroid field").length).toBe(2);
    expect(screen.getAllByText("Nebula").length).toBe(2);
    expect(screen.queryByText(/ASTEROID_FIELD|CYBERNETIC|PROPULSION/)).toBeNull();
    expect(screen.getByRole("button", { name: "The Federation of Sol" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Accept and open lobby" })).toBeTruthy();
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

    await waitFor(() => expect(screen.getByText("Value 9")).toBeTruthy());
    // Slice A is untouched.
    expect(screen.getByText("Value 11")).toBeTruthy();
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
    expect(screen.getByText("Value 11")).toBeTruthy();
  });

  it("reroll all slices requests a full redraw", async () => {
    const onGenerate = vi.fn((_request: MiltyGenerateRequest) =>
      Promise.resolve(proposal({ slices: [slice(["401", "402", "403", "404", "405"], 10)] })),
    );
    renderPreview(onGenerate);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Reroll all slices" }));
    expect(onGenerate.mock.calls[0][0]).toMatchObject({ reroll: "all" });
    await waitFor(() => expect(screen.getByText("Value 10")).toBeTruthy());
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
    expect(screen.getByText("Value 11")).toBeTruthy();
    expect(screen.getByText("Value 12")).toBeTruthy();
  });

  it("Back returns to the creator without accepting", async () => {
    const { onAccept, onBack } = renderPreview(() => Promise.resolve(proposal()));
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Back to the creator" }));
    expect(onBack).toHaveBeenCalledTimes(1);
    expect(onAccept).not.toHaveBeenCalled();
  });
});
