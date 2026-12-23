import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Log } from "./Log";

vi.mock("@/api/useBoardEditor", () => ({ useActivityFeed: () => ({ data: { entries: [], players: [] } }) }));
vi.mock("@/domains/game-shell/components/ActivityPanel", () => ({ EventsHub: () => null }));
vi.mock("@/domains/game-shell/components/ActivityPanel/describeActivity", () => ({ describeActivity: () => ({ headline: "" }) }));
vi.mock("@/domains/game-shell/components/ActivityPanel/useActivityContext", () => ({ useActivityContext: () => ({}) }));
vi.mock("@/domains/game-shell/components/ActivityPanel/useActivityUnread", () => ({ useActivityUnread: (open: boolean) => (open ? 0 : 3) }));

const panel = () => screen.getByRole("region", { name: "Activity", hidden: true });

describe("Activity folding to the edge", () => {
  it("leaves a tab with the unread count, moves the focus to it and back, and remembers the choice", async () => {
    render(<Log busy={false} />);
    expect(panel()).not.toHaveAttribute("inert");
    fireEvent.click(screen.getByRole("button", { name: "Fold Activity" }));
    const tab = screen.getByRole("button", { name: /Activity.*3 new/ });
    expect(panel()).toHaveAttribute("inert");
    await waitFor(() => expect(tab).toHaveFocus());
    expect(localStorage.getItem("ti4_fold_log")).toBe("true");
    fireEvent.click(tab);
    expect(panel()).not.toHaveAttribute("inert");
    await waitFor(() => expect(screen.getByRole("button", { name: "Fold Activity" })).toHaveFocus());
    expect(localStorage.getItem("ti4_fold_log")).toBe("false");
  });

  it("steps aside for a tactical action without changing the stored choice", () => {
    const { rerender } = render(<Log busy={false} />);
    rerender(<Log busy />);
    expect(panel()).toHaveAttribute("inert");
    fireEvent.click(screen.getByRole("button", { name: /Activity.*3 new/ }));
    expect(panel()).not.toHaveAttribute("inert");
    expect(localStorage.getItem("ti4_fold_log")).not.toBe("true");
    rerender(<Log busy={false} />);
    expect(panel()).not.toHaveAttribute("inert");
  });
});
