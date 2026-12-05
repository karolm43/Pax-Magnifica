import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { PaxCardMark } from "./PaxCardMark";

afterEach(() => setVariantData(null));

const withEntries = (entries: Record<string, Record<string, Record<string, unknown>>>) =>
  setVariantData({ variants: [PAX_CONTENT_SET], badges: {}, entries, decks: {} });

describe("PaxCardMark", () => {
  it("renders nothing in an official game", () => {
    setVariantData({ variants: [], badges: {}, entries: {}, decks: {} });
    render(<PaxCardMark category="agendas" id="some" />);
    expect(screen.queryByRole("img", { name: /Changed by PAX/ })).toBeNull();
  });

  it("renders nothing for a card kept official (no variant entry)", () => {
    withEntries({ agendas: { other: { alias: "other" } } });
    render(<PaxCardMark category="agendas" id="some" />);
    expect(screen.queryByRole("img", { name: /Changed by PAX/ })).toBeNull();
  });

  it("marks a card whose PAX version differs with the PAX icon", () => {
    withEntries({ agendas: { some: { alias: "some" } } });
    render(<PaxCardMark category="agendas" id="some" />);
    const mark = screen.getByRole("img", { name: "Changed by PAX" });
    expect(mark).toBeVisible();
    expect(mark.querySelector("svg [data-part='hex']")).not.toBeNull();
    expect(mark).not.toHaveAttribute("data-text-only");
  });

  it("keeps a visual hint for a text-only PAX card", () => {
    withEntries({ agendas: { some: { alias: "some", pax_status: "text-only" } } });
    render(<PaxCardMark category="agendas" id="some" />);
    const mark = screen.getByRole("img", { name: "Changed by PAX, not automated yet" });
    expect(mark).toHaveAttribute("data-text-only", "true");
  });

  it("treats a partially coded PAX card like a text-only one", () => {
    withEntries({ agendas: { some: { alias: "some", pax_status: "partial" } } });
    render(<PaxCardMark category="agendas" id="some" />);
    const mark = screen.getByRole("img", { name: "Changed by PAX, not automated yet" });
    expect(mark).toHaveAttribute("data-text-only", "true");
  });

  it("pins to the card corner on request", () => {
    withEntries({ action_cards: { sabotage: { alias: "sabotage" } } });
    render(<PaxCardMark category="action_cards" id="sabotage" corner />);
    expect(screen.getByRole("img", { name: "Changed by PAX" }).className).toMatch(/corner/);
  });
});
