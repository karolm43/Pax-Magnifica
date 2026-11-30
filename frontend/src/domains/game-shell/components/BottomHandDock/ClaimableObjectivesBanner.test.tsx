import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ClaimableObjectivesBanner } from "./ClaimableObjectivesBanner";

const claim = vi.fn<(player: string, objective: string) => Promise<void>>();
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ claimObjective: claim }),
}));

describe("ClaimableObjectivesBanner (RULES.md 41.5)", () => {
  beforeEach(() => {
    claim.mockReset();
    claim.mockResolvedValue(undefined);
  });

  it("shows nothing when no objective can be scored", () => {
    render(<ClaimableObjectivesBanner viewerId="p1" objectives={[]} />);
    expect(screen.queryByRole("region", { name: "Objectives you can score" })).toBeNull();
  });

  it("scores only on the holder's click, by the objective's full name", async () => {
    render(<ClaimableObjectivesBanner viewerId="p1" objectives={["btv"]} />);
    const region = screen.getByRole("region", { name: "Objectives you can score" });
    expect(region).toHaveTextContent("Only you can see this");
    expect(region).toHaveTextContent("Brave the Void");
    expect(claim).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /Score \+1/ }));
    await waitFor(() => expect(claim).toHaveBeenCalledWith("p1", "btv"));
  });

  it("lists every claimable objective - the player picks which one (one per combat)", () => {
    render(<ClaimableObjectivesBanner viewerId="p1" objectives={["btv", "uf"]} />);
    expect(screen.getAllByRole("button", { name: /Score \+1/ })).toHaveLength(2);
    expect(screen.getByText(/One objective per combat/)).toBeInTheDocument();
  });
});
