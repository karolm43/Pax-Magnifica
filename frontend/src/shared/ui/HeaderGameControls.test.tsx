import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { HeaderGameControls } from "./HeaderGameControls";

const seat = vi.hoisted(() => ({ network: true, host: false }));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: seat }),
}));
vi.mock("@/domains/network/WhoAmIBadge", () => ({
  HostSeatSwitch: () => <button>Test mode</button>,
}));
vi.mock("@/domains/network/NetworkPanel", () => ({
  InvitesButton: () => seat.host && <button>Invites</button>,
}));
vi.mock("@/domains/player/components/PlayerEditorModal", () => ({
  PlayerEditorModal: () => null,
}));
vi.mock("@/api/useBoardEditor", () => ({ useBoardEditor: () => ({}) }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({}) }));

describe("Header tools", () => {
  it.each([false, true])("keeps privileges behind More (host: %s)", (host) => {
    seat.host = host;
    render(
      <MemoryRouter>
        <HeaderGameControls />
      </MemoryRouter>,
    );
    const more = screen.getByRole("button", { name: "More" });
    expect(screen.queryByRole("group", { name: "Game tools" })).toBeNull();
    fireEvent.click(more);
    expect(screen.getByRole("button", { name: "Rules" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Report bug" })).toBeVisible();
    expect(!!screen.queryByRole("menu", { name: "God Mode" })).toBe(host);
    expect(!!screen.queryByRole("button", { name: "Invites" })).toBe(host);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(more).toHaveFocus();
    expect(more).toHaveAttribute("aria-expanded", "false");
  });
});
