import { render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { HAND_COVERING_OVERLAY_SELECTOR } from "@/hooks/useDecisionZone";
import { useDockCovered } from "./useDockCovered";

/**
 * T-0270: during space combat, ground combat and invasion the hand is NOT forced shut - it looks and
 * behaves as during the rest of the game, so a card that reacts in the combat window can be played
 * from the fan. Every other fullscreen window still folds the dock.
 */

/** The dock as the app renders it: the region named "Your hand", showing the hook's verdict. */
function DockProbe() {
  const [node, setNode] = useState<HTMLElement | null>(null);
  const covered = useDockCovered(node);
  return (
    <>
      <section ref={setNode} aria-label="Your hand" data-open="" />
      <output>{covered ? "covered" : "open"}</output>
    </>
  );
}

/** A fullscreen window as the overlays mount it: `data-keeps-hand` only on battle and invasion. */
function Window({ keepsHand }: { keepsHand: boolean }) {
  return (
    <div
      role="dialog"
      aria-label="Fullscreen window"
      data-fullscreen-overlay=""
      data-keeps-hand={keepsHand ? "" : undefined}
    />
  );
}

const hand = () => screen.getByRole("region", { name: "Your hand" });
const verdict = () => screen.getByRole("status").textContent;

describe("useDockCovered", () => {
  it("folds under a fullscreen window that does not keep the hand", async () => {
    render(<DockProbe />);
    expect(hand()).toBeInTheDocument();

    render(<Window keepsHand={false} />);
    await waitFor(() => expect(verdict()).toBe("covered"));
  });

  it("keeps the hand open once the window is marked as keeping it", async () => {
    render(<DockProbe />);

    // Today's behaviour for every window: the dock folds to its bar.
    const overlay = render(<Window keepsHand={false} />);
    await waitFor(() => expect(verdict()).toBe("covered"));

    // Battle / invasion: the same window, now marked, leaves the hand where the player left it.
    overlay.rerender(<Window keepsHand />);
    expect(overlay.getByRole("dialog")).toHaveAttribute("data-keeps-hand");
    await waitFor(() => expect(verdict()).toBe("open"));
  });

  it("folds again when another fullscreen window opens over the combat window", async () => {
    render(<DockProbe />);
    render(<Window keepsHand />);
    const plain = render(<Window keepsHand={false} />);
    await waitFor(() => expect(verdict()).toBe("covered"));

    // The combat window is all that is left: the fan comes back.
    plain.unmount();
    await waitFor(() => expect(verdict()).toBe("open"));
  });

  it("counts every fullscreen window except the ones keeping the hand", () => {
    const plain = document.createElement("div");
    plain.setAttribute("data-fullscreen-overlay", "");
    const battle = document.createElement("div");
    battle.setAttribute("data-fullscreen-overlay", "");
    battle.setAttribute("data-keeps-hand", "");

    expect(plain.matches(HAND_COVERING_OVERLAY_SELECTOR)).toBe(true);
    expect(battle.matches(HAND_COVERING_OVERLAY_SELECTOR)).toBe(false);
    // The marker alone marks nothing: a window has to be fullscreen to matter at all.
    const markerOnly = document.createElement("div");
    markerOnly.setAttribute("data-keeps-hand", "");
    expect(markerOnly.matches(HAND_COVERING_OVERLAY_SELECTOR)).toBe(false);
  });
});
