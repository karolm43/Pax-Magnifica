import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { PaxCardMark } from "./PaxCardMark";

afterEach(() => setVariantData(null));

describe("PaxCardMark", () => {
  it("renders nothing in an official game", () => {
    setVariantData({ variants: [], badges: {}, entries: {}, decks: {} });
    render(<PaxCardMark category="agendas" id="some" />);
    expect(screen.queryByText("PAX")).toBeNull();
  });

  it("renders nothing for a card kept official (no variant entry)", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: { agendas: { other: { alias: "other" } } },
      decks: {},
    });
    render(<PaxCardMark category="agendas" id="some" />);
    expect(screen.queryByText("PAX")).toBeNull();
  });

  it("marks a card whose PAX version differs", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: { agendas: { some: { alias: "some" } } },
      decks: {},
    });
    render(<PaxCardMark category="agendas" id="some" />);
    expect(screen.getByLabelText("PAX card")).toBeVisible();
    expect(screen.queryByText(/not automated/)).toBeNull();
  });

  it("adds the not-automated note for a text-only PAX card", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: { agendas: { some: { alias: "some", pax_status: "text-only" } } },
      decks: {},
    });
    render(<PaxCardMark category="agendas" id="some" />);
    expect(screen.getByLabelText("PAX card, not automated yet")).toBeVisible();
    expect(screen.getByText(/not automated/)).toBeVisible();
  });
});
