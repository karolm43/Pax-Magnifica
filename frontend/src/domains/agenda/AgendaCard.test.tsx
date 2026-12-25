/*
 * The agenda card face. A PAX card is recognised by the PAX mark, not by a fan source
 * badge: the backend still sends `badges` ("ABS" for Absol, "BSP" for Black Spectrum),
 * but the card must not print that text next to its name (user decision 2026-12-07).
 */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { setVariantData } from "@/entities/lookup/variantData";
import { AgendaCard } from "./AgendaCard";
import styles from "./AgendaOverlay.module.css";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const css = readFileSync(resolve(__dirname, "AgendaOverlay.module.css"), "utf8");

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

describe("the Council status line", () => {
  it("is always visible: nothing takes its place any more (T-0908)", () => {
    const rules = css.match(/^\.status \{[^}]*\}/gm);
    expect(rules).toHaveLength(1);
    expect(rules![0]).toContain("display: flex");
    expect(css).not.toMatch(/\.status[^{},]*\{[^}]*(visibility: hidden|display: none)/);
  });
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

/**
 * T-0437 (docs/audit/2026-12-09/WINDOWS_REVIEW.md N5): a long agenda scrolled inside the card with
 * no cue, so the text looked cut ("Against: All players except the player who cast"). The text box
 * now shows a "More below" button while there is text under its lower edge.
 */
describe("AgendaCard - long text shows that it scrolls", () => {
  const LONG_CARD = {
    id: "discretionary_spending",
    name: "Discretionary Spending",
    type: "Directive",
    target: "For/Against",
    text1: "For: All players gain trade goods equal to the number of planets they control.",
    text2: "Against: All players except the player who cast the most votes lose their trade goods.",
  };
  let scrollTop = 0;
  const geometry = (scrollHeight: number) => {
    const proto = HTMLElement.prototype;
    vi.spyOn(proto, "scrollHeight", "get").mockReturnValue(scrollHeight);
    vi.spyOn(proto, "clientHeight", "get").mockReturnValue(200);
    vi.spyOn(proto, "scrollTop", "get").mockImplementation(() => scrollTop);
  };

  afterEach(() => {
    vi.restoreAllMocks();
    scrollTop = 0;
  });

  it("offers More below while the text runs past the box and drops it at the end", () => {
    geometry(420);
    const scrollBy = vi.fn((options?: ScrollToOptions | number) => {
      scrollTop += typeof options === "object" ? (options.top ?? 0) : 0;
    });
    Object.defineProperty(HTMLElement.prototype, "scrollBy", { value: scrollBy, configurable: true });
    try {
      render(<AgendaCard card={LONG_CARD} />);
      const more = screen.getByRole("button", { name: "More below" });
      // The whole text is in the document: the cue only scrolls, it hides nothing.
      expect(screen.getByText(/Against: All players except the player who cast the most votes/)).toBeTruthy();
      const text = more.closest("article")!.querySelector("p")!.parentElement!;
      // The box that holds the text and the cue says so too (a hook for styling and the sweep).
      expect(text.parentElement).toHaveAttribute("data-more-below");
      expect(text.parentElement).toHaveClass(styles.agendaTextBox);
      expect(text).not.toContainElement(more);
      expect(css).toMatch(/\.agendaTextBox\s*\{[^}]*padding-bottom:\s*calc\(var\(--ds-btn-h-sm\) \+ 6px\)/);
      fireEvent.click(more);
      expect(scrollBy).toHaveBeenCalledTimes(1);
      scrollTop = 220;
      fireEvent.scroll(text);
      expect(screen.queryByRole("button", { name: "More below" })).toBeNull();
      expect(text.parentElement).not.toHaveAttribute("data-more-below");
    } finally {
      delete (HTMLElement.prototype as { scrollBy?: unknown }).scrollBy;
    }
  });

  it("shows no cue when the text fits", () => {
    geometry(200);
    render(<AgendaCard card={LONG_CARD} />);
    expect(screen.queryByRole("button", { name: "More below" })).toBeNull();
  });

  it("keeps the reveal upright below the lower of the HUD and banner edges", () => {
    expect(css).toMatch(/\.overlay\s*\{[^}]*inset: var\(--map-viewport-top, 0px\) 0 0/);
    expect(css).not.toMatch(/rotateY|perspective\(/);
  });
});
