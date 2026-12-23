import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { StrategyPicker } from "@/shared/ui/StrategyCardPicker/useStrategyPicker";
import { StrategyPick } from "./StrategyPick";

vi.mock("@/domains/tutorial/HelpPopover", () => ({ HelpPopover: () => null }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => undefined }));

const pick = vi.fn();
const player = (discordId: string, faction: string) => ({ discordId, faction, userName: discordId, color: discordId, scs: [] });
const saar = player("p1", "saar");
const xxcha = player("p2", "xxcha");

const picker = (over: Record<string, unknown> = {}) =>
  ({
    cards: [
      { id: "pok1leadership", initiative: 1, name: "Leadership", picked_by: null, trade_goods: 0 },
      { id: "pok2diplomacy", initiative: 2, name: "Diplomacy", picked_by: "p2", trade_goods: 0 },
      { id: "pok6warfare", initiative: 6, name: "Warfare", picked_by: null, trade_goods: 1 },
    ],
    players: [saar, xxcha], pickerPlayer: saar, mayPick: true, pickCount: 1, needsRecipient: false,
    recipients: [], recipient: null, setRecipient: vi.fn(), busy: false, pick, ...over,
  }) as unknown as StrategyPicker;

const show = (over?: Record<string, unknown>) => render(<StrategyPick picker={picker(over)} areas={false} />);
const card = (name: RegExp) => within(screen.getByRole("list", { name: "Strategy cards" })).getByRole("button", { name });

describe("StrategyPick", () => {
  beforeEach(() => pick.mockClear());

  it("opens the card's window on a click only, and Confirm choice takes it", () => {
    show();
    fireEvent.pointerEnter(card(/Warfare/));
    fireEvent.focus(card(/Warfare/));
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(card(/Warfare/));
    const confirmChoice = within(screen.getByRole("dialog", { name: "Warfare" })).getByRole("button", { name: "Confirm choice" });
    // Silent on click (the pick event answers it); data-main keeps the hover tick on this gold plate.
    expect(confirmChoice).toHaveAttribute("data-sound", "none");
    expect(confirmChoice).toHaveAttribute("data-main");
    fireEvent.click(confirmChoice);
    expect(pick).toHaveBeenCalledWith(6);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("switches to another card, and closes on the same card, Escape and a press outside without choosing", () => {
    show();
    fireEvent.click(card(/Warfare/));
    fireEvent.click(card(/Leadership/));
    expect(screen.getByRole("dialog")).toHaveAccessibleName("Leadership");
    fireEvent.click(card(/Leadership/));
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(card(/Leadership/));
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(card(/Leadership/));
    fireEvent.pointerDown(document.body);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(pick).not.toHaveBeenCalled();
  });

  it("moves the focus into the window from the keyboard and gives it back", () => {
    show();
    card(/Warfare/).focus();
    fireEvent.click(card(/Warfare/), { detail: 0 });
    expect(screen.getByRole("dialog")).toHaveFocus();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(card(/Warfare/)).toHaveFocus();
  });

  it("shows a taken card, and any card out of turn, without the button", () => {
    const { unmount } = show();
    fireEvent.click(card(/Diplomacy/));
    expect(screen.getByRole("dialog", { name: "Diplomacy" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Confirm choice/ })).toBeNull();
    unmount();
    show({ mayPick: false, pickerPlayer: xxcha });
    fireEvent.click(card(/Warfare/));
    expect(screen.getByRole("dialog", { name: "Warfare" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Confirm choice/ })).toBeNull();
  });

  it("waits for a name under Checks and Balances and says so", () => {
    const { rerender } = show({ needsRecipient: true, recipients: [xxcha] });
    fireEvent.click(card(/Warfare/));
    expect(screen.getByRole("button", { name: /Confirm choice.*First choose who gets it/ })).toBeDisabled();
    rerender(<StrategyPick picker={picker({ needsRecipient: true, recipients: [xxcha], recipient: "p2" })} areas={false} />);
    expect(screen.getByRole("button", { name: /Confirm choice.*gets Warfare/ })).toBeEnabled();
  });
});
