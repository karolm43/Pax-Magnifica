import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSettingsStore } from "@/state/appStore";
import { SettingsModal } from "./SettingsModal";

/** The store is shared by every test in this file; put it back after each one. */
const initialSettings = useSettingsStore.getState().settings;

function windowSize(width: number, height: number) {
  Object.defineProperty(window, "innerWidth", { value: width, configurable: true });
  Object.defineProperty(window, "innerHeight", { value: height, configurable: true });
  act(() => void window.dispatchEvent(new Event("resize")));
}

describe("SettingsModal", () => {
  // jsdom has no PointerEvent, which the switch dispatches.
  beforeEach(() => {
    vi.stubGlobal("PointerEvent", MouseEvent);
    windowSize(1920, 1080);
  });
  afterEach(() => {
    windowSize(1024, 768);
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

  // T-0703: the UI scale slider lives on Display, persists, and resets to 100%.
  it("changes the UI scale live, persists it, and resets to 100%", async () => {
    const user = userEvent.setup();
    render(<SettingsModal opened onClose={() => {}} />);
    await user.click(screen.getByRole("tab", { name: "Display" }));

    const slider = screen.getByRole("slider", { name: /UI scale/i });
    expect(slider).toHaveValue("1");

    fireEvent.change(slider, { target: { value: "1.25" } });
    expect(useSettingsStore.getState().settings.uiScale).toBe(1.25);
    const stored = JSON.parse(localStorage.getItem("ti4_settings") ?? "{}") as Record<string, unknown>;
    expect(stored.uiScale).toBe(1.25);
    // Readout shows effective = auto x slider (auto derived from this window).
    expect(slider).toHaveAttribute("aria-valuetext", "125%");
    expect(screen.getByText("125%")).toBeVisible();
    expect(screen.getByText(/Auto \d+% · Effective \d+%/)).toBeVisible();

    await user.click(screen.getByRole("button", { name: "Reset" }));
    expect(useSettingsStore.getState().settings.uiScale).toBe(1);
    expect(slider).toHaveValue("1");
    expect(slider).toHaveAttribute("aria-valuetext", "100%");
  });

  // Plan decision 69: a small window ends the slider earlier, says so, and keeps the stored choice.
  it("shows the UI scale in force in a small window and why it ends there", async () => {
    const user = userEvent.setup();
    useSettingsStore.getState().updateSettings({ uiScale: 1.5 });
    render(<SettingsModal opened onClose={() => {}} />);
    await user.click(screen.getByRole("tab", { name: "Display" }));
    const slider = screen.getByRole("slider", { name: /UI scale/i });
    expect(slider).toHaveValue("1.5");
    expect(screen.queryByText(/This window fits/)).toBeNull();

    windowSize(1366, 768);
    expect(slider).toHaveValue("1.25");
    expect(slider).toHaveAttribute("max", "1.25");
    expect(slider).toHaveAttribute("aria-valuetext", "125%");
    expect(screen.getByText("This window fits 125%; 150% is kept.")).toBeVisible();
    expect(useSettingsStore.getState().settings.uiScale).toBe(1.5);

    windowSize(1920, 1080);
    expect(slider).toHaveValue("1.5");
  });

  // T-0739: one click puts every window and minimized pill back at its default place.
  it("resets every saved window position and confirms in a polite live region", async () => {
    const user = userEvent.setup();
    localStorage.setItem("windowSlot.v1:decision", JSON.stringify({ x: 120, y: 80 }));
    localStorage.setItem("minimizedPill.pos.v2:x", JSON.stringify({ x: 10, y: 20 }));
    render(<SettingsModal opened onClose={() => {}} />);
    await user.click(screen.getByRole("tab", { name: "Display" }));

    await user.click(screen.getByRole("button", { name: "Reset window positions" }));

    expect(localStorage.getItem("windowSlot.v1:decision")).toBeNull();
    expect(localStorage.getItem("minimizedPill.pos.v2:x")).toBeNull();
    const notice = screen.getByText("Windows reset");
    expect(notice).toBeVisible();
    expect(notice).toHaveAttribute("aria-live", "polite");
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
