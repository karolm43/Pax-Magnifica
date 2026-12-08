import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { PromissoryPlayability } from "@/api/useFactionComponents";

/*
 * Trade Convoys (PAX) is played when your units use PRODUCTION - the engine opens the note's
 * reaction window for the production step, so the production window can offer it in place
 * (plain row, like Military Support in the strategy window). The play itself goes through the
 * usual note form, so the form is mocked here; the row is what this test guards.
 */

const playability = vi.hoisted(() => ({
  notes: {} as Record<string, PromissoryPlayability>,
}));

vi.mock("@/api/useFactionComponents", () => ({
  usePromissoryPlayability: () => ({ data: playability.notes }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({}),
}));
vi.mock("@/domains/game-shell/components/TurnControls/ActionCardPlayModal", () => ({
  ActionCardPlayModal: ({
    kind,
    cardId,
    cardName,
  }: {
    kind?: string;
    cardId: string;
    cardName: string;
  }) => (
    <div role="dialog" aria-label={`${kind ?? "card"} ${cardName} ${cardId}`} />
  ),
}));

const { TradeConvoysPrompt } = await import("./TradeConvoysPrompt");

const convoy = (over: Partial<PromissoryPlayability> = {}): PromissoryPlayability => ({
  note_id: "convoys",
  template: "convoys",
  owner_id: "p0",
  playable: true,
  reason: null,
  implemented: true,
  reaction: true,
  ...over,
});

describe("Trade Convoys in the production window", () => {
  it("offers the note while the engine says it is playable now", () => {
    playability.notes = { convoys: convoy() };
    render(<TradeConvoysPrompt playerId="p1" />);
    expect(
      screen.getByRole("group", { name: "Trade Convoys can be played" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Play Trade Convoys" }),
    ).toBeInTheDocument();
  });

  it("opens the usual note form (the form asks how much PRODUCTION to give up)", () => {
    playability.notes = { convoys: convoy() };
    render(<TradeConvoysPrompt playerId="p1" />);
    fireEvent.click(screen.getByRole("button", { name: "Play Trade Convoys" }));
    expect(
      screen.getByRole("dialog", { name: "note Trade Convoys convoys" }),
    ).toBeInTheDocument();
  });

  it("shows nothing when the note is not playable (production already started)", () => {
    playability.notes = { convoys: convoy({ playable: false, reason: "Trade Convoys is played when your units use PRODUCTION." }) };
    render(<TradeConvoysPrompt playerId="p1" />);
    expect(screen.queryByRole("group", { name: /can be played/ })).toBeNull();
  });

  it("shows nothing for a different note", () => {
    playability.notes = {
      ms: convoy({ note_id: "ms", template: "ms" }),
    };
    render(<TradeConvoysPrompt playerId="p1" />);
    expect(screen.queryByRole("group", { name: /can be played/ })).toBeNull();
  });

  it("disables the play while the window is busy", () => {
    playability.notes = { convoys: convoy() };
    render(<TradeConvoysPrompt playerId="p1" disabled />);
    expect(screen.getByRole("button", { name: "Play Trade Convoys" })).toBeDisabled();
  });
});
