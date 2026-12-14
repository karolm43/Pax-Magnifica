/* T-0472: the incoming-transmission broadcast — channel label, switching,
 * quote text present from the start, voice clip on click, idle auto-advance
 * (and none under reduced motion). Voices are mocked; audio never plays. */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import Transmission, { AUTO_ADVANCE_MS } from "./Transmission";

const voices = vi.hoisted(() => ({
  hasVoice: vi.fn(() => true),
  sayVoice: vi.fn(() => true),
  sayTransmission: vi.fn(() => true),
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

beforeEach(() => {
  vi.clearAllMocks();
  voices.hasVoice.mockReturnValue(true);
  voices.sayVoice.mockReturnValue(true);
  voices.sayTransmission.mockReturnValue(true);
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

  it("changes channel with Next channel and plays the transmission sting", () => {
    render(<Transmission factions={FACTIONS} />);
    fireEvent.click(screen.getByRole("button", { name: "Next channel" }));
    expect(channelLabelText()).toContain("The Barony of Letnev");
    expect(voices.sayTransmission).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Previous channel" }));
    expect(channelLabelText()).toContain("The Emirates of Hacan");
    expect(voices.sayTransmission).toHaveBeenCalledTimes(2);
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
    // Fisher–Yates with random() = 0 swaps the pair: Letnev opens, and Next
    // walks the shuffled order back to Hacan.
    vi.spyOn(Math, "random").mockReturnValue(0);
    render(<Transmission factions={FACTIONS} />);
    expect(channelLabelText()).toContain("The Barony of Letnev");
    fireEvent.click(screen.getByRole("button", { name: "Next channel" }));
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
    // Auto-advance is silent: no transmission sting without a click.
    expect(voices.sayTransmission).not.toHaveBeenCalled();
  });

  it("stops auto-advance while the Pause toggle is on (WCAG 2.2.2)", () => {
    vi.useFakeTimers();
    render(<Transmission factions={FACTIONS} />);
    const toggle = screen.getByRole("button", { name: "Pause auto-advance" });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(toggle);
    // The label changes with the state (and aria-pressed mirrors it): a
    // pressed toggle reads "Resume auto-advance".
    const pressed = screen.getByRole("button", { name: "Resume auto-advance" });
    expect(pressed).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByRole("button", { name: "Pause auto-advance" })).toBeNull();
    act(() => {
      vi.advanceTimersByTime(AUTO_ADVANCE_MS * 3);
    });
    expect(channelLabelText()).toContain("The Emirates of Hacan");
    // Resuming restarts the idle timer (and the label flips back).
    fireEvent.click(pressed);
    expect(screen.getByRole("button", { name: "Pause auto-advance" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    act(() => {
      vi.advanceTimersByTime(AUTO_ADVANCE_MS);
    });
    expect(channelLabelText()).toContain("The Barony of Letnev");
  });

  it("pauses auto-advance on hover and resumes on leave", () => {
    vi.useFakeTimers();
    render(<Transmission factions={FACTIONS} />);
    const region = screen.getByRole("region", { name: "Faction transmission" });
    fireEvent.mouseOver(region);
    act(() => {
      vi.advanceTimersByTime(AUTO_ADVANCE_MS * 2);
    });
    expect(channelLabelText()).toContain("The Emirates of Hacan");
    fireEvent.mouseOut(region);
    act(() => {
      vi.advanceTimersByTime(AUTO_ADVANCE_MS);
    });
    expect(channelLabelText()).toContain("The Barony of Letnev");
  });

  it("pauses auto-advance while focus is inside the broadcast", () => {
    vi.useFakeTimers();
    render(<Transmission factions={FACTIONS} />);
    const next = screen.getByRole("button", { name: "Next channel" });
    fireEvent.focusIn(next);
    act(() => {
      vi.advanceTimersByTime(AUTO_ADVANCE_MS * 2);
    });
    expect(channelLabelText()).toContain("The Emirates of Hacan");
    fireEvent.focusOut(next);
    act(() => {
      vi.advanceTimersByTime(AUTO_ADVANCE_MS);
    });
    expect(channelLabelText()).toContain("The Barony of Letnev");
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
    const { rerender } = render(<Transmission factions={FACTIONS} />);
    fireEvent.click(screen.getByRole("button", { name: "Next channel" }));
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

  it("does not auto-advance under reduced motion", () => {
    stubReducedMotion(true);
    vi.useFakeTimers();
    render(<Transmission factions={FACTIONS} />);
    expect(channelLabelText()).toContain("The Emirates of Hacan");
    act(() => {
      vi.advanceTimersByTime(AUTO_ADVANCE_MS * 3);
    });
    expect(channelLabelText()).toContain("The Emirates of Hacan");
    // No auto-advance under reduced motion ⇒ no pause toggle either.
    expect(screen.queryByRole("button", { name: /auto-advance/ })).toBeNull();
  });
});
