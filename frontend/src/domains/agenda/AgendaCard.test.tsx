/*
 * The agenda card face. A PAX card is recognised by the PAX mark, not by a fan source
 * badge: the backend still sends `badges` ("ABS" for Absol, "BSP" for Black Spectrum),
 * but the card must not print that text next to its name (user decision 2026-12-07).
 */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { setVariantData } from "@/entities/lookup/variantData";
import { AgendaCard } from "./AgendaCard";

const PAX_CARD = {
  id: "absol_hyperlane",
  name: "Hyperlane Development Program",
  type: "Law",
  target: "For/Against",
  text1: null,
  text2: null,
};

afterEach(() => {
  setVariantData(null);
  cleanup();
});

describe("AgendaCard - a PAX card shows the PAX mark, not a source badge", () => {
  it("renders a PAX agenda with no ABS text", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: { absol: "ABS", black_spectrum: "BSP" },
      entries: {
        agendas: {
          absol_hyperlane: {
            alias: "absol_hyperlane",
            text: "PAX text",
            variantSource: "absol",
          },
        },
      },
      decks: {},
    });

    render(<AgendaCard card={PAX_CARD} />);

    expect(screen.getByText(/Hyperlane Development Program/)).toBeTruthy();
    expect(screen.queryByText("ABS")).toBeNull();
    expect(screen.queryByLabelText("Absol card")).toBeNull();
    expect(screen.getByRole("img", { name: "Changed by PAX" })).toBeTruthy();
  });
});
