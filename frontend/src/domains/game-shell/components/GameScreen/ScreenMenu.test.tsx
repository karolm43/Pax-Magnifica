import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useParams } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useMainTabStore } from "@/domains/navigation/mainTabStore";
import { soundForClick } from "@/shared/audio/uiSounds";
import { useAppStore, useSettingsStore } from "@/state/appStore";
import { ScreenMenu } from "./ScreenMenu";

const Here = () => <output>{useParams().mapid}</output>;

function show() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={["/game/alpha"]}>
        <Routes><Route path="/game/:mapid" element={<><Here /><ScreenMenu /><button type="button">Map</button></>} /></Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Menu" }));
}
const menu = () => screen.queryByRole("group", { name: "Menu" });
const games = () => screen.queryByRole("group", { name: "Open games" });

beforeEach(() => void vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response("{}")))));
afterEach(() => { localStorage.clear(); vi.unstubAllGlobals(); });

describe("ScreenMenu", () => {
  it("closes when the focus leaves it", () => {
    show();
    const first = within(menu()!).getByRole("button", { name: "Settings" });
    act(() => first.focus());
    expect(menu()).toBeInTheDocument();
    act(() => screen.getByRole("button", { name: "Map" }).focus());
    expect(menu()).toBeNull();
  });

  it("opens the full log without leaving the page", () => {
    useMainTabStore.setState({ current: "objectives", request: null });
    useAppStore.setState({ activityPanelOpen: false });
    show();
    fireEvent.click(within(menu()!).getByRole("button", { name: /Full log/ }));
    expect(useAppStore.getState().activityPanelOpen).toBe(true);
    expect(useMainTabStore.getState().request).toBeNull();
    useAppStore.setState({ activityPanelOpen: false });
  });

  it("Skip phase is silent on click: the new phase in the feed sounds (T-0894)", () => {
    const { settings } = useSettingsStore.getState();
    useSettingsStore.setState({ settings: { ...settings, skipPhases: true } });
    try {
      show();
      expect(soundForClick(within(menu()!).getByRole("button", { name: "Skip phase" }))).toBeNull();
      expect(soundForClick(within(menu()!).getByRole("button", { name: "Undo" }))).toBe("click");
    } finally {
      act(() => useSettingsStore.setState({ settings }));
    }
  });

  it("lists the open games only when there is one to switch to", () => {
    show();
    expect(games()).toBeNull();
  });

  it("Escape leaves the name of a game first, then the menu", () => {
    localStorage.setItem("activeTabs", JSON.stringify(["beta"]));
    show();
    fireEvent.click(screen.getByRole("button", { name: "Rename beta" }));
    fireEvent.change(screen.getByRole("textbox", { name: "Name of the game" }), { target: { value: "x" } });
    fireEvent.keyDown(screen.getByRole("textbox", { name: "Name of the game" }), { key: "Escape" });
    expect(screen.getByRole("button", { name: "Rename beta" })).toBeVisible();
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(menu()).toBeNull();
  });

  it("switches, renames and closes an open game", () => {
    localStorage.setItem("activeTabs", JSON.stringify(["alpha", "beta", "gamma"]));
    show();
    const list = within(games()!);
    expect(list.getByRole("button", { name: /^alpha/ })).toHaveAttribute("aria-current", "true");

    fireEvent.click(list.getByRole("button", { name: "Rename beta" }));
    const name = list.getByRole("textbox", { name: "Name of the game" });
    fireEvent.change(name, { target: { value: "Friday game" } });
    fireEvent.keyDown(name, { key: "Enter" });
    fireEvent.click(list.getByRole("button", { name: "Close gamma" }));
    expect(list.queryByRole("button", { name: "gamma" })).toBeNull();
    expect(JSON.parse(localStorage.getItem("activeTabs")!)).toEqual(["alpha", "beta"]);

    fireEvent.click(list.getByRole("button", { name: "Friday game" }));
    expect(screen.getByRole("status")).toHaveTextContent("beta");
    expect(menu()).toBeNull();
  });
});
