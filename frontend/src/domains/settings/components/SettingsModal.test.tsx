import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSettingsStore } from "@/state/appStore";
import { SettingsModal } from "./SettingsModal";

/** The store is shared by every test in this file; put it back after each one. */
const initialSettings = useSettingsStore.getState().settings;

describe("SettingsModal", () => {
  // jsdom has no PointerEvent, which the switch dispatches.
  beforeEach(() => void vi.stubGlobal("PointerEvent", MouseEvent));
  afterEach(() => {
    act(() => useSettingsStore.setState({ settings: initialSettings }));
    localStorage.clear();
    vi.unstubAllGlobals();
  });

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

  // T-0314: an emptied field falls back to the 10 s default, not the old 20 s.
  it("falls back to a 10 s reaction window when the field is emptied", async () => {
    const user = userEvent.setup();
    useSettingsStore.getState().updateSettings({ reactionWindowSeconds: 30 });
    render(<SettingsModal opened onClose={() => {}} />);

    // The row is the labelled one; the number input itself has no accessible name
    // (`NumberInput` drops `aria-label` and is not a `Field.Control`), so the box is found
    // inside the row by its role.
    const row = screen.getByText("Window length (seconds)").closest("div");
    await user.clear(within(row as HTMLElement).getByRole("textbox"));

    expect(useSettingsStore.getState().settings.reactionWindowSeconds).toBe(10);
  });
});
