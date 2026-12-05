import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSettingsStore } from "@/state/appStore";
import { SettingsModal } from "./SettingsModal";

describe("SettingsModal", () => {
  // jsdom has no PointerEvent, which the switch dispatches.
  beforeEach(() => void vi.stubGlobal("PointerEvent", MouseEvent));
  afterEach(() => void vi.unstubAllGlobals());

  it("switches the two directions of the players' hands separately, both on by default", async () => {
    const user = userEvent.setup();
    render(<SettingsModal opened onClose={() => {}} />);
    await user.click(screen.getByRole("tab", { name: "Display" }));
    const others = screen.getByRole("switch", { name: "Show other players' hands" });
    const mine = screen.getByRole("switch", { name: "Show my hand to other players" });
    expect(others).toBeChecked();
    expect(mine).toBeChecked();

    await user.click(mine);
    expect(useSettingsStore.getState().settings).toMatchObject({
      showPlayerHands: true,
      showMyHand: false,
    });
    await user.click(others);
    expect(useSettingsStore.getState().settings.showPlayerHands).toBe(false);
  });

  // T-0080: the eight variant switches are gone; PAX lives in the menu and the setup wizard.
  it("has no Variants tab", () => {
    render(<SettingsModal opened onClose={() => {}} />);
    expect(screen.queryByRole("tab", { name: "Variants" })).toBeNull();
  });
});
