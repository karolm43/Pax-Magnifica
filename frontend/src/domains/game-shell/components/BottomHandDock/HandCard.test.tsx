import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { getActionCard } from "@/entities/lookup/actionCards";
import { lookupLoreOr } from "@/entities/lore/lookupLore";
import { HandCard } from "./HandCard";

const dockCss = readFileSync(resolve(__dirname, "BottomHandDock.module.css"), "utf-8");
const block = (selector: string) =>
  new RegExp(`${selector.replace(/[.[\]]/g, "\\$&")}\\s*\\{([^}]*)\\}`).exec(dockCss)?.[1] ?? "";

// Sabotage: a short name, a long timing window and flavour text.
const CARD = "sabo1";

describe("HandCard (hand dock card tile)", () => {
  it("playable: full name as the accessible name, can be picked up, play state in the tag line", () => {
    render(
      <HandCard
        tab="actions"
        id={CARD}
        play={{ playable: true, reason: null }}
        onDragChange={() => {}}
      />,
    );
    const card = screen.getByRole("button", { name: "Sabotage" });
    expect(card).toHaveAttribute("data-state", "playable");
    expect(card).toHaveAccessibleDescription(/drag onto the play zone/);
    expect(card.closest("[draggable]")).toHaveAttribute("draggable", "true");
  });

  it("locked: muted, cannot be picked up, the reason is in the description and the quick view", () => {
    render(
      <HandCard
        tab="actions"
        id={CARD}
        play={{ playable: false, reason: "No action card is being played" }}
        onDragChange={() => {}}
        onPlay={() => {}}
      />,
    );
    const card = screen.getByRole("button", { name: "Sabotage" });
    expect(card).toHaveAttribute("data-state", "locked");
    expect(card).toHaveAccessibleDescription(/can't be played now: No action card is being played/);
    expect(card.closest("[draggable]")).toHaveAttribute("draggable", "false");
    fireEvent.click(card);
    expect(screen.getByText(/Can't be played now: No action card/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Play Sabotage" })).toBeNull();
    expect(block(".card[data-locked]")).toMatch(/opacity/);
  });

  it("whole card tile: full card-back art, name clamped to 1 line (full name stays accessible)", () => {
    expect(block(".cardArt")).toMatch(/width:\s*100%/);
    expect(block(".cardName")).toMatch(/-webkit-line-clamp:\s*1/);
  });

  it("reaction window: a static amber marker on the tile, no pulse (DecisionCenter holds the signal)", () => {
    render(
      <HandCard
        tab="actions"
        id={CARD}
        reaction
        play={{ playable: true, reason: null }}
        onDragChange={() => {}}
      />,
    );
    const card = screen.getByRole("button", { name: "Sabotage" });
    expect(card).toHaveAttribute("data-state", "reaction");
    expect(card).toHaveTextContent("Window open now");
    const marker = block(".card[data-reaction][data-playable]");
    expect(marker).toMatch(/border-color:\s*rgb\(250, 204, 21\)/);
    expect(marker).not.toMatch(/animation/);
    expect(block(".tab[data-reaction]")).toMatch(/border-color/);
    expect(block(".tab[data-reaction]")).not.toMatch(/animation/);
    expect(dockCss).not.toMatch(/@keyframes/);
  });

  it("quick view: name, window and text up front; phase and lore only on demand", () => {
    const data = getActionCard(CARD)!;
    const flavor = lookupLoreOr("actionCard", data.alias, data.flavorText);
    const onPlay = vi.fn();
    render(
      <HandCard
        tab="actions"
        id={CARD}
        play={{ playable: true, reason: null }}
        onDragChange={() => {}}
        onPlay={onPlay}
        onReveal={() => {}}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Sabotage" }));
    expect(screen.getByText("Cancel that action card.")).toBeInTheDocument();
    expect(screen.queryByText("Any phase")).toBeNull();
    if (flavor) expect(screen.queryByText(flavor)).toBeNull();

    const more = screen.getByRole("button", { name: "Phase & lore" });
    expect(more).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(more);
    expect(screen.getByText("Any phase")).toBeInTheDocument();
    if (flavor) expect(screen.getByText(flavor)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Play Sabotage" }));
    expect(onPlay).toHaveBeenCalledTimes(1);
  });
});
