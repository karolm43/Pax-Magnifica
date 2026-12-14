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
import Transmission, { AUTO_ADVANCE_MS, REVEAL } from "./Transmission";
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

  it("polish T-0601: tight bottom, block left, light edge-safe scrim, centred ink, right-edge clip (CSS text)", () => {
    const css = readFileSync(resolve(__dirname, "Transmission.module.css"), "utf-8");
    const block = (selector: string): string =>
      css.match(new RegExp(`${selector}\\s*\\{([^}]*)`))?.[1] ?? "";
    const overlay = block("\\.overlay");
    // Gap under the block gone: small bottom offset, no bottom padding (was
    // clamp(20px,4.5vh,48px) + lg padding = a 68px band at 1080p).
    expect(overlay).toContain("bottom: calc(max(0px, 100% - 100svh) + clamp(12px, 1.5vh, 18px))");
    expect(overlay).toContain("padding: var(--ds-space-lg) var(--ds-space-xl) 0");
    expect(overlay).not.toContain("4.5vh");
    // Block a little further left, 12px floor (was calc(35.08svh - 260px), min 0).
    expect(overlay).toContain("left: clamp(12px, calc(35.08svh - 288px)");
    expect(overlay).not.toContain("calc(35.08svh - 260px)");
    // Speaker stays centred under title/quote/author (same flex centre line).
    expect(overlay).toContain("align-items: center");
    // One light radial pool, shifted left (less haze on the right), reaching
    // alpha 0 before every box edge; the two 0.5 pools are gone.
    expect(overlay).toContain("ellipse 52% 60% at 42% 50%");
    expect(overlay).toContain("rgb(5 4 3 / 0.34)");
    expect(overlay).toContain("transparent 72%");
    expect(css).not.toContain("rgb(5 4 3 / 0.5)");
    expect(css).not.toContain("ellipse 78% 70%");
    // Lighter blur: no backdrop blur on the speaker, no 24px quote smear.
    expect(css).not.toContain("backdrop-filter");
    expect(css).not.toContain("0 0 24px rgb(0 0 0");
    // Ink centre = button centre: full 0.22em tracking as first-line indent
    // (shrink-to-fit boxes grow by the indent, so half would under-correct).
    expect(block("\\.channelKicker")).toContain("text-indent: 0.22em");
    expect(block("\\.channelName")).toContain("text-indent: 0.22em");
    expect(block("\\.author")).toContain("text-indent: 0.22em");
    // Balanced quote lines (no lone last word).
    expect(block("\\.quote")).toContain("text-wrap: balance");
    // Right-edge seam cut inside the mask's transparent last 3%.
    expect(block("\\.portrait")).toContain("clip-path: inset(0 3% 0 0)");
  });

  it("sequences the unveil: kicker, name, divider, quote lines, author, speaker (T-0601, CSS text)", () => {
    const css = readFileSync(resolve(__dirname, "Transmission.module.css"), "utf-8");
    const block = (selector: string): string =>
      css.match(new RegExp(`${selector}\\s*\\{([^}]*)`))?.[1] ?? "";
    // Each stage consumes its own delay variable (set by the component).
    expect(block("\\.channelKicker")).toContain("var(--kicker-d");
    expect(block("\\.channelName")).toContain("var(--name-d");
    expect(block("\\.divider")).toContain("var(--divider-d");
    expect(block("\\.word")).toContain("var(--d");
    expect(block("\\.author")).toContain("var(--author-d");
    expect(block("\\.speakerButton")).toContain("var(--speaker-d");
    // The letter decode is gone.
    expect(css).not.toContain("decodeLetter");
    // Reduced motion stops every stage (media query and the .reduced class).
    const media = css.slice(css.indexOf("@media (prefers-reduced-motion: reduce)"));
    for (const cls of ["channelKicker", "channelName", "divider", "word", "author", "speakerButton"]) {
      expect(media, `${cls} in the reduced-motion query`).toContain(`.${cls}`);
      expect(css, `${cls} under .reduced`).toContain(`.reduced .${cls}`);
    }
  });

  it("animates nothing that changes layout: the block keeps its final size from frame one (T-0601, CSS text)", () => {
    const css = readFileSync(resolve(__dirname, "Transmission.module.css"), "utf-8");
    const keyframes = [...css.matchAll(/@keyframes\s+([\w-]+)\s*\{([\s\S]*?)\n\}/g)];
    const names = keyframes.map((k) => k[1]);
    // Anti-vacuity: every reveal stage's keyframes were parsed.
    for (const name of ["wordUnveil", "riseIn", "nameUnveil", "drawOut", "diamondGlint", "speakerIn"]) {
      expect(names).toContain(name);
    }
    // Allowlist (not a denylist), so any other property — hyphenated layout
    // ones like letter-spacing or margin-top included — fails here.
    const allowed = new Set([
      "opacity",
      "transform",
      "filter",
      "color",
      "text-shadow",
      "box-shadow",
      "mask-image",
      "mask-size",
      "mask-position",
      "-webkit-mask-image",
      "-webkit-mask-size",
      "-webkit-mask-position",
    ]);
    for (const [, name, body] of keyframes) {
      const props = [...body.matchAll(/([a-z-]+)\s*:/g)].map((m) => m[1]);
      expect(props.length, `@keyframes ${name} declares properties`).toBeGreaterThan(0);
      for (const prop of props) {
        expect(allowed.has(prop), `@keyframes ${name} animates "${prop}"`).toBe(true);
      }
    }
    // Anti-vacuity of the guard itself: a layout property would be caught.
    expect(allowed.has("letter-spacing")).toBe(false);
    expect(allowed.has("margin-top")).toBe(false);
  });

  it("remounts the speaker per channel, so its reveal replays after the new author (T-0601)", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    render(<Transmission factions={FACTIONS} />);
    const first = await screen.findByRole("button", { name: "Play The Emirates of Hacan voice line" });
    advanceOneChannel();
    const second = await screen.findByRole("button", { name: "Play The Barony of Letnev voice line" });
    // A fresh element: its `speakerIn` (class) animation starts over.
    expect(second).not.toBe(first);
    expect(first.isConnected).toBe(false);
    expect(second.className).toBe(first.className);
    expect(second.className).not.toBe("");
  });

  it("re-times pending words after a re-wrap, never moves started ones, and cleans up (T-0601)", () => {
    // Controllable clock, layout, ResizeObserver and rAF.
    let now = 1000;
    vi.spyOn(performance, "now").mockImplementation(() => now);
    let perLine = 3;
    const wordIndex = (el: HTMLElement) => Number(el.dataset.word ?? Number.NaN);
    vi.spyOn(HTMLElement.prototype, "offsetTop", "get").mockImplementation(function (this: HTMLElement) {
      const i = wordIndex(this);
      return Number.isNaN(i) ? 0 : Math.floor(i / perLine) * 30;
    });
    vi.spyOn(HTMLElement.prototype, "offsetLeft", "get").mockImplementation(function (this: HTMLElement) {
      const i = wordIndex(this);
      return Number.isNaN(i) ? 0 : (i % perLine) * 50;
    });
    vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(40);
    const observers: { cb: () => void; disconnect: ReturnType<typeof vi.fn>; observed: Element[] }[] = [];
    vi.stubGlobal(
      "ResizeObserver",
      class {
        cb: () => void;
        disconnect = vi.fn();
        observed: Element[] = [];
        constructor(cb: () => void) {
          this.cb = cb;
          observers.push(this);
        }
        observe(el: Element) {
          this.observed.push(el);
        }
        unobserve() {}
      },
    );
    vi.stubGlobal("requestAnimationFrame", (fn: FrameRequestCallback) => {
      fn(0);
      return 1;
    });
    vi.stubGlobal("cancelAnimationFrame", () => undefined);

    const { unmount } = render(<Transmission factions={FACTIONS} />);
    const quote = screen.getByRole("blockquote");
    const words = () => [...quote.querySelectorAll<HTMLElement>("[data-word]")];
    const delay = (el: HTMLElement) => Number.parseInt(el.style.getPropertyValue("--d"), 10);
    const observer = observers.at(-1);
    expect(observer?.observed).toContain(quote); // the quote box, not the inline layer
    const before = words().map(delay);

    // Mid-reveal (1.5 s in) the quote re-wraps to one word per line.
    now += 1500;
    perLine = 1;
    act(() => observer?.cb());
    const after = words().map(delay);
    before.forEach((prev, i) => {
      if (prev <= 1500) expect(after[i], `started word ${i} kept`).toBe(prev);
      else expect(after[i], `pending word ${i} not in the past`).toBeGreaterThanOrEqual(1500);
    });
    expect(after).not.toEqual(before); // anti-vacuity: pending words were re-timed

    // Long after the reveal finished, another re-wrap changes nothing.
    now += 20_000;
    perLine = 2;
    act(() => observer?.cb());
    expect(words().map(delay)).toEqual(after);

    unmount();
    expect(observer?.disconnect).toHaveBeenCalled();
  });

  it("times the author from each channel's own quote, never the previous one's (T-0601)", () => {
    vi.useFakeTimers();
    const wordIndex = (el: HTMLElement) => Number(el.dataset.word ?? Number.NaN);
    vi.spyOn(HTMLElement.prototype, "offsetTop", "get").mockImplementation(function (this: HTMLElement) {
      const i = wordIndex(this);
      return Number.isNaN(i) ? 0 : Math.floor(i / 3) * 30;
    });
    // Hacan's quote and Deepwrought's (tilde pieces) wrap to different line
    // counts under the fake three-words-per-line layout.
    render(
      <Transmission
        factions={[FACTIONS[0], faction("deepwrought", "The Deepwrought Scholarate")]}
      />,
    );
    const expectAuthorAfterLastLine = () => {
      const quote = screen.getByRole("blockquote");
      const words = [...quote.querySelectorAll<HTMLElement>("[data-word]")];
      const firstOfLast = words[Math.floor((words.length - 1) / 3) * 3];
      const lastLineStart = Number.parseInt(firstOfLast.style.getPropertyValue("--d"), 10);
      const overlay = quote.closest<HTMLElement>("[data-reveal]");
      const author = Number.parseInt(overlay?.style.getPropertyValue("--author-d") ?? "", 10);
      expect(author).toBe(lastLineStart + REVEAL.lineSweep + REVEAL.authorAfter);
      expect(Number.parseInt(overlay?.style.getPropertyValue("--speaker-d") ?? "", 10)).toBe(
        author + REVEAL.speakerAfter,
      );
      return words.length;
    };
    const hacanWords = expectAuthorAfterLastLine();
    advanceOneChannel();
    expect(channelLabelText()).toContain("The Deepwrought Scholarate");
    const deepWords = expectAuthorAfterLastLine();
    // Anti-vacuity: the two quotes wrap to a different number of lines.
    expect(Math.ceil(deepWords / 3)).not.toBe(Math.ceil(hacanWords / 3));
  });

  it("reserves the speaker slot without a voice clip, so the quote sits at the same height (T-0601)", async () => {
    voices.hasVoice.mockReturnValue(false);
    render(<Transmission factions={FACTIONS} />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.queryByRole("button", { name: /voice line/ })).toBeNull();
    const label = screen.getByText(
      (_content, element) =>
        element?.tagName === "P" && (element.textContent ?? "").includes("Incoming transmission"),
    );
    // Same four-slot stack as with a voice: title, divider, quote, speaker slot.
    const siblings = [...(label.parentElement?.children ?? [])];
    expect(siblings.map((el) => el.tagName)).toEqual(["P", "SPAN", "DIV", "SPAN"]);
    expect(siblings[3]?.getAttribute("aria-hidden")).toBe("true");
    const css = readFileSync(resolve(__dirname, "Transmission.module.css"), "utf-8");
    const block = (selector: string): string =>
      css.match(new RegExp(`${selector}\\s*\\{([^}]*)`))?.[1] ?? "";
    // The slot has the button's outer box (height + margin).
    expect(block("\\.speakerSlot")).toContain("height: var(--ds-btn-h-md)");
    expect(block("\\.speakerSlot")).toContain("margin-top: 2px");
    expect(block("\\.speakerButton")).toContain("height: var(--ds-btn-h-md)");
    expect(block("\\.speakerButton")).toContain("margin-top: 2px");
  });

  it("swaps the reserved slot for the speaker in place once the voice bank loads (T-0601)", async () => {
    render(<Transmission factions={FACTIONS} />);
    const label = screen.getByText(
      (_content, element) =>
        element?.tagName === "P" && (element.textContent ?? "").includes("Incoming transmission"),
    );
    const overlay = label.parentElement as HTMLElement;
    // Before the bank resolves: the slot already holds the place.
    expect(overlay.children).toHaveLength(4);
    expect(overlay.lastElementChild?.tagName).toBe("SPAN");
    await screen.findByRole("button", { name: "Play The Emirates of Hacan voice line" });
    expect(overlay.children).toHaveLength(4);
    expect(overlay.lastElementChild?.tagName).toBe("BUTTON");
  });

  it("unveils the quote line by line, left to right, then the author and speaker (T-0601)", async () => {
    // jsdom has no layout: fake one — three words per line, 50px apart.
    const wordIndex = (el: HTMLElement) => Number(el.dataset.word ?? Number.NaN);
    vi.spyOn(HTMLElement.prototype, "offsetTop", "get").mockImplementation(function (this: HTMLElement) {
      const i = wordIndex(this);
      return Number.isNaN(i) ? 0 : Math.floor(i / 3) * 30;
    });
    vi.spyOn(HTMLElement.prototype, "offsetLeft", "get").mockImplementation(function (this: HTMLElement) {
      const i = wordIndex(this);
      return Number.isNaN(i) ? 0 : (i % 3) * 50;
    });
    vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(40);
    render(<Transmission factions={FACTIONS} />);
    const quote = screen.getByRole("blockquote");
    const words = [...quote.querySelectorAll<HTMLElement>("[data-word]")];
    expect(words.length).toBeGreaterThanOrEqual(9); // anti-vacuity: 3+ lines
    const delay = (el: HTMLElement) => Number.parseInt(el.style.getPropertyValue("--d"), 10);
    // Line starts step forward; inside a line the delay grows left to right.
    const lineStarts = words.filter((_, i) => i % 3 === 0).map(delay);
    expect(lineStarts[0]).toBe(REVEAL.quote);
    for (let li = 1; li < lineStarts.length; li += 1) {
      expect(lineStarts[li]).toBeGreaterThan(lineStarts[li - 1]);
    }
    expect(delay(words[1])).toBeGreaterThan(delay(words[0]));
    expect(delay(words[2])).toBeGreaterThan(delay(words[1]));
    expect(delay(words[2]) - delay(words[0])).toBeLessThanOrEqual(REVEAL.lineSweep);
    // Title -> divider -> quote -> author -> speaker, on the overlay.
    const speaker = await screen.findByRole("button", { name: "Play The Emirates of Hacan voice line" });
    const overlay = speaker.parentElement as HTMLElement;
    expect(overlay.dataset.reveal).toBe("unveil");
    const v = (name: string) => Number.parseInt(overlay.style.getPropertyValue(name), 10);
    expect(v("--kicker-d")).toBeLessThan(v("--name-d"));
    expect(v("--name-d")).toBeLessThan(v("--divider-d"));
    expect(v("--divider-d")).toBeLessThan(REVEAL.quote);
    const lastWord = Math.max(...words.map(delay));
    expect(v("--author-d")).toBeGreaterThan(lastWord);
    expect(v("--speaker-d")).toBeGreaterThan(v("--author-d"));
    // The decorative layer is hidden; the whole quote is read once, intact.
    expect(words[0].closest("[aria-hidden]")).not.toBeNull();
    expect(screen.getByText(/no price too great for the Hacan/i)).toBeInTheDocument();
  });

  it("keeps a long quote calm: all line starts fit the REVEAL window (T-0601)", () => {
    // Every word on its own line: the step shrinks so the last line still
    // starts within REVEAL.linesSpan of the first.
    vi.spyOn(HTMLElement.prototype, "offsetTop", "get").mockImplementation(function (this: HTMLElement) {
      return Number(this.dataset.word ?? 0) * 30;
    });
    render(<Transmission factions={[faction("deepwrought", "The Deepwrought Scholarate")]} />);
    const words = [...screen.getByRole("blockquote").querySelectorAll<HTMLElement>("[data-word]")];
    expect(words.length).toBeGreaterThan(6);
    const delays = words.map((el) => Number.parseInt(el.style.getPropertyValue("--d"), 10));
    expect(Math.min(...delays)).toBe(REVEAL.quote);
    expect(Math.max(...delays)).toBeLessThanOrEqual(REVEAL.quote + REVEAL.linesSpan);
  });

  it("replays the unveil on every channel change (text remounts per channel, T-0601)", () => {
    vi.useFakeTimers();
    render(<Transmission factions={FACTIONS} />);
    const before = screen.getByRole("blockquote");
    advanceOneChannel();
    const after = screen.getByRole("blockquote");
    expect(after).not.toBe(before);
    expect(after.querySelectorAll("[data-word]").length).toBeGreaterThan(0);
  });

  it("shows the whole quote at once under reduced motion: plain text, no unveil pieces (T-0601)", () => {
    stubReducedMotion(true);
    render(<Transmission factions={FACTIONS} />);
    const quote = screen.getByRole("blockquote");
    expect(quote.querySelectorAll("[data-word]")).toHaveLength(0);
    expect(quote.querySelector("[aria-hidden]")).toBeNull();
    expect(quote.textContent).toMatch(/^“.*no price too great for the Hacan.*”$/i);
    const label = screen.getByText(
      (_content, element) =>
        element?.tagName === "P" && (element.textContent ?? "").includes("Incoming transmission"),
    );
    expect((label.parentElement as HTMLElement).dataset.reveal).toBe("static");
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
    // Each break sits immediately after an unveil piece ending in "~" (T-0601:
    // pieces are words, split only after the tildes).
    for (const wbr of breaks) {
      expect(wbr.previousElementSibling?.textContent?.endsWith("~")).toBe(true);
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
