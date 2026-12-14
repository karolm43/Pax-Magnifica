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

  it("plays a real voice clip from the speaker button by the channel label", async () => {
    render(<Transmission factions={FACTIONS} />);
    const speaker = await screen.findByRole("button", {
      name: "Play The Emirates of Hacan voice line",
    });
    fireEvent.click(speaker);
    expect(voices.sayVoice).toHaveBeenCalledWith("hacan", "special");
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
