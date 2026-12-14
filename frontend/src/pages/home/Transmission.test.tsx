/* T-0472/T-0538: the incoming-transmission broadcast — channel label,
 * quote text present from the start, voice clip on click, and channels that
 * simply rotate on their own (no Previous/Pause/Next controls, and rotation
 * runs even while hovered/focused and under reduced motion). Voices are
 * mocked; audio never plays. */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { getFactionLore } from "@/entities/lore/factionLore";
import Transmission, { AUTO_ADVANCE_MS } from "./Transmission";
import { PORTRAIT_FRAMING } from "./portraitFraming";

const voices = vi.hoisted(() => ({
  hasVoice: vi.fn(() => true),
  sayVoice: vi.fn(() => true),
  loadVoices: vi.fn(() => Promise.resolve(undefined)),
}));

vi.mock("@/shared/audio/voices", () => voices);

function faction(id: string, name: string): FactionInfo {
  return {
    id,
    name,
    source: "base",
    home_system: null,
    home_planets: [],
    starting_fleet: null,
    preferred_colours: [],
    starting_tech_options: [],
    starting_tech_amount: 0,
    starting_tech: [],
    abilities: [],
    faction_tech: [],
    leaders: [],
    units: [],
    promissory_notes: [],
    commodities: 0,
    complexity: null,
    breakthrough: null,
    starting_units: [],
  };
}

const FACTIONS = [
  faction("hacan", "The Emirates of Hacan"),
  faction("letnev", "The Barony of Letnev"),
];

function stubReducedMotion(reduced: boolean) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      matches: reduced,
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(() => false),
    })),
  );
}

/** The channel label <p> (text split across the name node). */
function channelLabelText(): string {
  const el = screen.getByText(
    (_content, element) =>
      element?.tagName === "P" && (element.textContent ?? "").includes("Incoming transmission"),
  );
  return el.textContent ?? "";
}

function advanceOneChannel() {
  act(() => {
    vi.advanceTimersByTime(AUTO_ADVANCE_MS);
  });
}

/** The element carrying the portrait framing CSS variables, if any. */
function framedElement(container: HTMLElement): HTMLElement | undefined {
  return [...container.querySelectorAll<HTMLElement>("[style]")].find(
    (el) => el.style.getPropertyValue("--portrait-scale") !== "",
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  voices.hasVoice.mockReturnValue(true);
  voices.sayVoice.mockReturnValue(true);
  voices.loadVoices.mockResolvedValue(undefined);
  stubReducedMotion(false);
  // Channels are shuffled per mount; pin Math.random near 1 so the shuffle is
  // the identity (first channel stays the first faction) unless a test says
  // otherwise.
  vi.spyOn(Math, "random").mockReturnValue(0.999999);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Transmission", () => {
  it("shows the channel label with the first faction and its quote text", () => {
    render(<Transmission factions={FACTIONS} />);
    expect(channelLabelText()).toContain("The Emirates of Hacan");
    // Full quote present in the document from the start (accessible copy).
    expect(screen.getByText(/no price too great for the Hacan/i)).toBeInTheDocument();
  });

  it("has no Previous / Pause / Next controls (T-0538)", () => {
    render(<Transmission factions={FACTIONS} />);
    expect(screen.queryByRole("button", { name: "Previous channel" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Next channel" })).toBeNull();
    expect(screen.queryByRole("button", { name: /auto-advance/ })).toBeNull();
  });

  it("plays a real voice clip from the speaker button under the quote (T-0598)", async () => {
    render(<Transmission factions={FACTIONS} />);
    const speaker = await screen.findByRole("button", {
      name: "Play The Emirates of Hacan voice line",
    });
    fireEvent.click(speaker);
    expect(voices.sayVoice).toHaveBeenCalledWith("hacan", "special");
  });

  it("keeps the title alone on its line: divider, then quote, then speaker (T-0598)", async () => {
    render(<Transmission factions={FACTIONS} />);
    const speaker = await screen.findByRole("button", {
      name: "Play The Emirates of Hacan voice line",
    });
    const label = screen.getByText(
      (_content, element) =>
        element?.tagName === "P" && (element.textContent ?? "").includes("Incoming transmission"),
    );
    // Overlay children in stack order: title <p>, divider <span>, quote box
    // <div> (holding the blockquote), speaker <button> — the speaker is no
    // longer a sibling sharing the title's row, so the title stays centred.
    const siblings = [...(label.parentElement?.children ?? [])];
    expect(siblings.map((el) => el.tagName)).toEqual(["P", "SPAN", "DIV", "BUTTON"]);
    expect(siblings[1]?.textContent).toBe("");
    expect(siblings[1]?.getAttribute("aria-hidden")).toBe("true");
    expect(siblings[2]?.querySelector("blockquote")).not.toBeNull();
    expect(speaker).toBe(siblings[3]);
    const quote = screen.getByText(/no price too great for the Hacan/i);
    expect(
      quote.compareDocumentPosition(speaker) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("makes the overlay content-height and the speaker round (T-0598, CSS text)", () => {
    const css = readFileSync(resolve(__dirname, "Transmission.module.css"), "utf-8");
    const block = (selector: string): string =>
      css.match(new RegExp(`${selector}\\s*\\{([^}]*)`))?.[1] ?? "";
    // No fixed height / reserved quote height left to open a gap under the
    // title for short quotes; the T-0539 left anchoring is kept.
    expect(block("\\.overlay")).toContain("35.08svh");
    expect(block("\\.overlay")).toContain("gap: var(--ds-space-xs)");
    expect(css).not.toContain("height: clamp(240px");
    expect(css).not.toContain("min-height: 108px");
    expect(css).not.toContain(".channelRow");
    // Ornament + small-caps author + round speaker.
    expect(block("\\.divider")).toContain("height: 1px");
    expect(block("\\.author")).toContain("text-transform: uppercase");
    expect(block("\\.speakerButton")).toContain("border-radius: 999px");
    // Attempt 2: two-line title (small kicker, larger unbreakable name) and
    // the quote wraps at <wbr/>s, with break-word only as last-resort fallback.
    expect(block("\\.channelKicker")).toContain("font-size: var(--ds-fz-xs)");
    expect(block("\\.channelName")).toContain("font-size: var(--ds-fz-md)");
    expect(block("\\.channelName")).toContain("white-space: nowrap");
    expect(block("\\.channelName")).toContain("hyphens: none");
    expect(block("\\.quote")).toContain("overflow-wrap: break-word");
    expect(css).not.toContain("overflow-wrap: anywhere");
  });

  it("offers a break opportunity after every ~ in the quote, text unchanged (T-0598 attempt 2)", () => {
    const { container } = render(
      <Transmission factions={[faction("deepwrought", "The Deepwrought Scholarate")]} />,
    );
    const loreQuote = getFactionLore("deepwrought")?.quote?.trim() ?? "";
    const tildes = [...loreQuote].filter((ch) => ch === "~").length;
    expect(tildes).toBeGreaterThan(0);
    const blockquote = container.querySelector("blockquote");
    expect(blockquote).not.toBeNull();
    const breaks = [...(blockquote?.querySelectorAll("wbr") ?? [])];
    expect(breaks).toHaveLength(tildes);
    // Each break sits immediately after its "~" letter span.
    for (const wbr of breaks) {
      expect(wbr.previousElementSibling?.textContent).toBe("~");
    }
    // Presentation only: the quote text itself is the lore text, unchanged.
    expect(blockquote?.textContent).toContain(loreQuote);
    expect(screen.getByText(/Together~sing~one~together/i)).toBeInTheDocument();
  });

  it("renders the title as kicker + faction name with non-breaking hyphens (T-0598 attempt 2)", () => {
    render(<Transmission factions={[faction("mahact", "The Mahact Gene-Sorcerers")]} />);
    const label = screen.getByText(
      (_content, element) =>
        element?.tagName === "P" && (element.textContent ?? "").includes("Incoming transmission"),
    );
    const [kicker, name] = [...label.querySelectorAll("span")];
    expect(kicker?.textContent).toBe("Incoming transmission");
    // Rendered with U+2011 non-breaking hyphens: no line break inside the
    // hyphenated name, and the plain hyphen form is gone from the render.
    expect(name?.textContent).toBe("The Mahact Gene‑Sorcerers");
    expect(name?.textContent).not.toContain("Gene-Sorcerers");
  });

  it("hides the speaker button when the faction has no clip", async () => {
    voices.hasVoice.mockReturnValue(false);
    render(<Transmission factions={FACTIONS} />);
    // loadVoices settles, then the (absent) clip keeps the button hidden.
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.queryByRole("button", { name: /voice line/ })).toBeNull();
  });

  it("shuffles the channel order per mount (injected Math.random)", () => {
    // Fisher–Yates with random() = 0 swaps the pair: Letnev opens, and the
    // auto-advance walks the shuffled order back to Hacan.
    vi.spyOn(Math, "random").mockReturnValue(0);
    vi.useFakeTimers();
    render(<Transmission factions={FACTIONS} />);
    expect(channelLabelText()).toContain("The Barony of Letnev");
    advanceOneChannel();
    expect(channelLabelText()).toContain("The Emirates of Hacan");
  });

  it("auto-advances after ~12 s while idle", () => {
    vi.useFakeTimers();
    render(<Transmission factions={FACTIONS} />);
    expect(channelLabelText()).toContain("The Emirates of Hacan");
    act(() => {
      vi.advanceTimersByTime(AUTO_ADVANCE_MS);
    });
    expect(channelLabelText()).toContain("The Barony of Letnev");
    // Auto-advance is silent: it never plays a voice clip on its own.
    expect(voices.sayVoice).not.toHaveBeenCalled();
  });

  it("advances even while hovered (hover no longer pauses, T-0538)", () => {
    vi.useFakeTimers();
    render(<Transmission factions={FACTIONS} />);
    const region = screen.getByRole("region", { name: "Faction transmission" });
    fireEvent.mouseOver(region);
    advanceOneChannel();
    expect(channelLabelText()).toContain("The Barony of Letnev");
  });

  it("advances even while focus is inside the broadcast (T-0538)", () => {
    vi.useFakeTimers();
    render(<Transmission factions={FACTIONS} />);
    const region = screen.getByRole("region", { name: "Faction transmission" });
    fireEvent.focusIn(region);
    advanceOneChannel();
    expect(channelLabelText()).toContain("The Barony of Letnev");
  });

  it("cleans up its rotation timer on unmount (no duplicated timers)", () => {
    vi.useFakeTimers();
    const { unmount } = render(<Transmission factions={FACTIONS} />);
    expect(vi.getTimerCount()).toBeGreaterThan(0);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
    // Advancing after unmount is a no-op, not a stray setState.
    act(() => {
      vi.advanceTimersByTime(AUTO_ADVANCE_MS * 2);
    });
  });

  it("degrades to the circular faction icon when every portrait file fails", () => {
    const { container } = render(<Transmission factions={FACTIONS} />);
    // Walk the whole candidate chain (own file → … → faction icon) by failing
    // each decorative portrait <img> in turn.
    for (let i = 0; i < 8; i += 1) {
      const decorative = [...container.querySelectorAll("img")].find((img) => img.alt === "");
      if (!decorative) break;
      fireEvent.error(decorative);
    }
    // The fallback renders inside the decorative aria-hidden stage, so query
    // the DOM directly: the circular faction icon (alt = faction id) is there
    // and no portrait candidate remains.
    expect(container.querySelector('img[alt="hacan"]')).not.toBeNull();
    expect(container.querySelector('img[src*="faction_portraits"]')).toBeNull();
  });

  it("keeps the same channel across rerenders — the shuffle is seeded once, invisibly", () => {
    vi.useFakeTimers();
    const { rerender } = render(<Transmission factions={FACTIONS} />);
    advanceOneChannel();
    expect(channelLabelText()).toContain("The Barony of Letnev");
    // A rerender with a fresh array identity (and even a different Math.random
    // afterwards) must not reshuffle or swap the visible channel.
    vi.spyOn(Math, "random").mockReturnValue(0);
    rerender(<Transmission factions={[...FACTIONS]} />);
    expect(channelLabelText()).toContain("The Barony of Letnev");
    rerender(<Transmission factions={FACTIONS} />);
    expect(channelLabelText()).toContain("The Barony of Letnev");
  });

  it("shows no faction while loading, then seeds once and never swaps the first channel", () => {
    const { container, rerender } = render(<Transmission ready={false} />);
    // Neutral placeholder: the label alone, no portrait, no quote, no name.
    expect(channelLabelText()).toBe("Incoming transmission");
    expect(container.querySelector('img[src*="faction_portraits"]')).toBeNull();
    expect(screen.queryByText(/no price too great/i)).toBeNull();

    // Data arrives (identity shuffle is pinned in beforeEach): Hacan is the
    // head of the seeded order and becomes — and stays — the first channel.
    rerender(<Transmission ready factions={FACTIONS} />);
    expect(channelLabelText()).toContain("The Emirates of Hacan");
    vi.spyOn(Math, "random").mockReturnValue(0);
    rerender(<Transmission ready factions={[...FACTIONS]} />);
    expect(channelLabelText()).toContain("The Emirates of Hacan");
  });

  it("still changes channel under reduced motion (without the animation)", () => {
    stubReducedMotion(true);
    vi.useFakeTimers();
    render(<Transmission factions={FACTIONS} />);
    expect(channelLabelText()).toContain("The Emirates of Hacan");
    advanceOneChannel();
    expect(channelLabelText()).toContain("The Barony of Letnev");
    expect(screen.queryByRole("button", { name: /auto-advance/ })).toBeNull();
  });

  it("puts the neutral framing variables on the portrait box by default", () => {
    const { container } = render(<Transmission factions={FACTIONS} />);
    const framed = framedElement(container);
    expect(framed).toBeDefined();
    expect(framed?.style.getPropertyValue("--portrait-scale")).toBe("1");
    expect(framed?.style.getPropertyValue("--portrait-x")).toBe("0%");
    expect(framed?.style.getPropertyValue("--portrait-y")).toBe("0%");
  });

  it("consumes the framing variables in the CSS module transform", () => {
    // jsdom renders no CSS modules, so read the stylesheet as text: a var-name
    // typo on either side (component sets, CSS consumes) must fail here.
    const css = readFileSync(resolve(__dirname, "Transmission.module.css"), "utf-8");
    expect(css).toContain("var(--portrait-scale");
    expect(css).toContain("var(--portrait-x");
    expect(css).toContain("var(--portrait-y");
  });

  it("puts a faction's framing entry on its portrait box as CSS variables", () => {
    PORTRAIT_FRAMING.hacan = { scale: 1.4, x: 5, y: -10 };
    try {
      const { container } = render(<Transmission factions={FACTIONS} />);
      const framed = framedElement(container);
      expect(framed).toBeDefined();
      expect(framed?.style.getPropertyValue("--portrait-scale")).toBe("1.4");
      expect(framed?.style.getPropertyValue("--portrait-x")).toBe("5%");
      expect(framed?.style.getPropertyValue("--portrait-y")).toBe("-10%");
    } finally {
      delete PORTRAIT_FRAMING.hacan;
    }
  });
});
