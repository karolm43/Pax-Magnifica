import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { getActionCard } from "@/entities/lookup/actionCards";
import { lookupLoreOr } from "@/entities/lore/lookupLore";
import { setVariantData } from "@/entities/lookup/variantData";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { HandCard } from "./HandCard";

const dockCss = readFileSync(resolve(__dirname, "BottomHandDock.module.css"), "utf-8");
const block = (selector: string) =>
  new RegExp(`^${selector.replace(/[.[\]]/g, "\\$&")}\\s*\\{([^}]*)\\}`, "m").exec(dockCss)?.[1] ?? "";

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

  it("queued (RULES.md 54.17): marked Queued, not draggable, no Play button, name includes queued", () => {
    const onPlay = vi.fn();
    render(
      <HandCard
        tab="actions"
        id={CARD}
        queued
        play={{ playable: true, reason: null }}
        onDragChange={() => {}}
        onPlay={onPlay}
      />,
    );
    const card = screen.getByRole("button", { name: /Sabotage.*queued/i });
    expect(card).toHaveAttribute("data-state", "queued");
    expect(card).toHaveAttribute("data-queued", "true");
    expect(card).toHaveTextContent("Queued");
    expect(card.closest("[draggable]")).toHaveAttribute("draggable", "false");
    expect(card).toHaveAccessibleDescription(/queued.*resolves in turn order after this pause/i);
    fireEvent.click(card);
    expect(screen.getByText(/Queued - it resolves in turn order after this pause/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Play Sabotage" })).toBeNull();
    expect(onPlay).not.toHaveBeenCalled();
    expect(block(".card[data-queued]")).toMatch(/dashed/);
  });

  it("queued note tile: same Queued state on the Notes tab", () => {
    render(
      <HandCard tab="notes" id="acq" queued onDragChange={() => {}} onPlay={() => {}} />,
    );
    const card = screen.getByRole("button", { name: /queued/i });
    expect(card).toHaveAttribute("data-state", "queued");
    expect(card.closest("[draggable]")).toHaveAttribute("draggable", "false");
  });

  it("not queued: no Queued marker (another player's queue never reaches this hand)", () => {
    render(
      <HandCard
        tab="actions"
        id={CARD}
        play={{ playable: true, reason: null }}
        onDragChange={() => {}}
      />,
    );
    const card = screen.getByRole("button", { name: "Sabotage" });
    expect(card).not.toHaveAttribute("data-queued");
    expect(card).not.toHaveTextContent("Queued");
    expect(card.closest("[draggable]")).toHaveAttribute("draggable", "true");
  });

  it("whole card tile: full card-back art", () => {
    expect(block(".cardArt")).toMatch(/width:\s*100%/);
  });

  // T-0438 (review item 11): the longest catalog name wraps whole instead of one line cut with
  // "..."; the full name is the accessible name + tooltip. T-0492 (group G): it wraps only between
  // words - the tile widens to its longest word (min 84 px) instead of hyphenating mid-word.
  it("long name: wraps between words at the 12 px floor, full name is the accessible name", () => {
    const name = getActionCard("assassin")!.name;
    expect(name.length).toBeGreaterThan(22);
    render(<HandCard tab="actions" id="assassin" onDragChange={() => {}} />);
    const card = screen.getByRole("button", { name });
    expect(card).toHaveAttribute("title", expect.stringContaining(name));
    const css = block(".cardName");
    expect(css).toMatch(/-webkit-line-clamp:\s*3/);
    expect(css).toMatch(/hyphens:\s*manual/);
    expect(css).toMatch(/overflow-wrap:\s*normal/);
    expect(css).not.toMatch(/break-word|break-all|hyphens:\s*auto/);
    expect(css).toMatch(/font-size:\s*var\(--text-data\)/);
    expect(css).not.toMatch(/text-overflow|nowrap/);
    const tile = block(".card");
    expect(tile).toMatch(/width:\s*min-content/);
    expect(tile).toMatch(/min-width:\s*84px/);
    expect(block(".fan .card")).toMatch(/flex-direction:\s*column/);
    expect(block(".fan .card")).toMatch(/width:\s*108px/);
    expect(block(".fan .cardTag")).toMatch(/justify-content:\s*center/);
    expect(block(".fan .cardName")).toMatch(/display:\s*block;\s*overflow:\s*visible/);
    expect(block(".fan .cardTagText")).toMatch(/white-space:\s*normal/);
    // The ellipsis tag never widens the tile.
    expect(dockCss).toMatch(/^\.cardTag\s*\{[^}]*contain:\s*inline-size/m);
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

  it("quick view: phase, lore, window and text up front; how to play; no reveal button", () => {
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
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Sabotage" }));
    expect(screen.getByText("Cancel that action card.")).toBeInTheDocument();
    expect(screen.getByText("Any phase")).toBeInTheDocument();
    if (flavor) expect(screen.getByText(flavor)).toBeInTheDocument();
    expect(screen.getByText(/Drag this card onto the play zone/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Phase & lore" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Reveal to all players/ })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Play Sabotage" }));
    expect(onPlay).toHaveBeenCalledTimes(1);
  });

  // T-0081: a PAX-changed card carries the PAX mark in the tile corner and next to the name
  // in the quick view; an official card carries none.
  it("PAX mark: on a changed card's tile and quick view, never on an official card", () => {
    const { unmount } = render(<HandCard tab="actions" id={CARD} />);
    expect(screen.queryByRole("img", { name: /Changed by PAX/ })).toBeNull();
    unmount();

    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: { action_cards: { [CARD]: { alias: CARD } } },
      decks: {},
    });
    try {
      render(<HandCard tab="actions" id={CARD} />);
      expect(screen.getByRole("img", { name: "Changed by PAX" }).className).toMatch(/corner/);
      fireEvent.click(screen.getByRole("button", { name: "Sabotage" }));
      expect(screen.getAllByRole("img", { name: "Changed by PAX" })).toHaveLength(2);
      expect(block(".card")).toMatch(/position:\s*relative/);
    } finally {
      setVariantData(null);
    }
  });
});
