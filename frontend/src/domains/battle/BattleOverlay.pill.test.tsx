/*
 * The battle window's return pill joins the shared pill tray (T-0521): minimized, it sits in
 * the one tray next to the other window pills instead of at its own old fixed spot, and
 * clicking it brings the battle back.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { DraggablePill } from "@/shared/ui/DraggablePill";
import { pillStorageKey } from "@/shared/ui/PillTray";
import { BattleReturnPill } from "./BattleOverlay";

const css = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8");
const block = (selector: string) =>
  new RegExp(`\\n${selector.replace(/[.[\]]/g, "\\$&")}\\s*\\{([^}]*)\\}`).exec(css)?.[1] ?? "";

beforeAll(() => {
  // jsdom has no PointerEvent - without it the event loses the cursor coordinates.
  window.PointerEvent ??= MouseEvent as unknown as typeof PointerEvent;
});
beforeEach(() => localStorage.clear());

describe("battle return pill in the tray (T-0521)", () => {
  it("sits in the shared tray next to another window's pill and restores on click", () => {
    const restore = vi.fn();
    render(
      <>
        <DraggablePill
          tray
          storageKey={pillStorageKey("Construction - primary")}
          className="pill"
          title="Restore the window"
          onRestore={() => {}}
        >
          Construction - primary
        </DraggablePill>
        <BattleReturnPill label="Battle in progress — return" title="Return to the battle" onRestore={restore} />
      </>,
    );

    const trays = screen.getAllByRole("group", { name: "Minimized windows" });
    expect(trays).toHaveLength(1);
    const battlePill = within(trays[0]).getByRole("button", {
      name: "Battle in progress — return",
    });
    // In the tray it is laid out by the tray, not pinned by its own fixed-position rule.
    expect(battlePill.style.position).toBe("");
    expect(battlePill).toHaveAttribute("title", "Return to the battle · drag to move");

    fireEvent.click(battlePill);
    expect(restore).toHaveBeenCalledTimes(1);
  });

  it("the spectator join pill says 'Join the battle', not 'Return' (T-0521 attempt 2)", () => {
    render(
      <BattleReturnPill label="Battle in progress — join" title="Join the battle" onRestore={() => {}} />,
    );
    const pill = screen.getByRole("button", { name: "Battle in progress — join" });
    expect(pill).toHaveAttribute("title", "Join the battle · drag to move");
  });

  it("dragging it out stores its spot under its own key", () => {
    render(<BattleReturnPill label="Battle in progress — join" title="Join the battle" onRestore={() => {}} />);
    const pill = screen.getByRole("button", { name: "Battle in progress — join" });
    fireEvent.pointerDown(pill, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.pointerMove(window, { clientX: 200, clientY: 150 });
    fireEvent.pointerUp(window);

    expect(localStorage.getItem(pillStorageKey("Battle in progress"))).not.toBeNull();
    expect(screen.getByRole("button", { name: "Battle in progress — join" }).style.position).toBe(
      "fixed",
    );
    expect(screen.queryByRole("group", { name: "Minimized windows" })).toBeNull();
  });

  it("the pill class carries no fixed position of its own", () => {
    const pillCss = block(".returnPill");
    expect(pillCss).not.toMatch(/position:\s*fixed/);
    expect(pillCss).not.toMatch(/(^|[^-])left\s*:/);
    expect(pillCss).not.toMatch(/(^|[^-])bottom\s*:/);
    expect(pillCss).not.toMatch(/transform\s*:/);
  });
});
