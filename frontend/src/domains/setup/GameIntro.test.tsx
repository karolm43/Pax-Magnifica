import { StrictMode } from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import type { IntroPlayer } from "./introPlayers";
import GameIntro from "./GameIntro";

const motion = vi.hoisted(() => ({ reduced: false }));
vi.mock("@/shared/motion/motionPolicy", () => ({
  prefersReducedMotion: () => motion.reduced,
}));

class FakeAudio {
  crossOrigin = "";
  volume = 1;
  pause(): void {}
  play(): Promise<void> {
    return Promise.resolve();
  }
}

const CREUSS_QUOTES = [
  '"We do not mean to offend the honored ambassador. We mean only to imply that should his ship attempt to pass through the gate, it will not return." - Emissary Taivra',
  "Historically, many renowned adventurers have expressed interest in exploring Shaleri space. Historically, those people died shortly thereafter under questionable circumstances.",
];

const faction = (
  overrides: Partial<FactionInfo> & Pick<FactionInfo, "id" | "name">,
): FactionInfo => ({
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
  ...overrides,
});

const CREUSS = faction({
  id: "ghost",
  name: "The Ghosts of Creuss",
  home_system: "17",
  home_planets: ["creuss"],
  quotes: CREUSS_QUOTES,
  information:
    "Shaleri Passage\nPopulation: Unknown\nGovernment: Unknown\nLeadership: Unknown\nDisposition: Enigmatic\nTendencies: Expansionist",
});

const HACAN = faction({
  id: "hacan",
  name: "The Emirates of Hacan",
  home_system: "16",
  home_planets: ["arretze", "hercant", "kamdorn"],
});

const PLAYERS: IntroPlayer[] = [
  {
    id: "p1",
    name: "Alice",
    faction: CREUSS,
    color: "red",
    isBot: false,
    difficulty: null,
  },
  {
    id: "p2",
    name: "Bob",
    faction: HACAN,
    color: "blue",
    isBot: true,
    difficulty: "Normal",
  },
];

describe("GameIntro spotlight schedule", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    motion.reduced = false;
    vi.stubGlobal("Audio", FakeAudio);
    vi.stubGlobal("AudioContext", undefined);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("shows nothing in the spotlight before 3 s, then each faction in turn, then the roster", () => {
    render(<GameIntro players={PLAYERS} onFinish={() => undefined} />);

    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(2999);
    });
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("list", { name: "Factions in this game" }),
    ).not.toBeInTheDocument();

    // At 3 s the first seated faction takes the spotlight.
    act(() => {
      vi.advanceTimersByTime(1);
    });
    const first = screen.getByRole("region", {
      name: "The Ghosts of Creuss",
    });
    // Only the second quote: the lore quote belongs to the roster card.
    expect(
      within(first).queryByText(/We do not mean to offend the honored ambassador/),
    ).not.toBeInTheDocument();
    expect(within(first).queryByText(/Emissary Taivra/)).not.toBeInTheDocument();
    expect(
      within(first).getByText(/Historically, many renowned adventurers/),
    ).toBeInTheDocument();
    expect(within(first).getAllByRole("blockquote")).toHaveLength(1);
    expect(within(first).getByText("Shaleri Passage")).toBeInTheDocument();
    const terms = within(first).getAllByRole("term");
    expect(terms.map((term) => term.textContent)).toContain("Population");
    expect(within(first).getAllByRole("definition")).toHaveLength(5);
    expect(within(first).getAllByText("Unknown")).toHaveLength(3);
    expect(within(first).getByText("Alice")).toBeInTheDocument();
    expect(within(first).getByText("Human")).toBeInTheDocument();
    const globe = within(first).getByRole("img", { name: "Creuss" });
    const globeImg = globe.querySelector("img");
    expect(globeImg).toHaveAttribute("src", "/static/tiles_hd/planet/51_Creuss.webp");
    // Cropped into the globe circle from the tile, not the whole hex.
    expect(globe).toHaveStyle({ width: "152px", height: "152px" });
    expect(globeImg).toHaveStyle({
      width: "585.4814814814815px",
      left: "-213.92592592592592px",
      top: "-150.5925925925926px",
    });

    // 2 players -> 19 s each; the first faction is still on stage just before.
    act(() => {
      vi.advanceTimersByTime(18_999);
    });
    expect(
      screen.getByRole("region", { name: "The Ghosts of Creuss" }),
    ).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(
      screen.queryByRole("region", { name: "The Ghosts of Creuss" }),
    ).not.toBeInTheDocument();
    const second = screen.getByRole("region", {
      name: "The Emirates of Hacan",
    });
    expect(within(second).getByText("Bob")).toBeInTheDocument();
    expect(within(second).getByText(/Bot/)).toBeInTheDocument();
    expect(within(second).getAllByRole("img")).toHaveLength(3);

    // After the last slot all cards settle into the roster row.
    act(() => {
      vi.advanceTimersByTime(19_000);
    });
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    const roster = screen.getByRole("list", {
      name: "Factions in this game",
    });
    const cards = within(roster).getAllByRole("listitem");
    expect(cards).toHaveLength(2);
    expect(within(roster).getByText("The Ghosts of Creuss")).toBeInTheDocument();
    expect(within(roster).getByText("The Emirates of Hacan")).toBeInTheDocument();
    // The roster card keeps the lore quote and its author.
    expect(
      within(roster).getByText(/We do not mean to offend the honored ambassador/),
    ).toBeInTheDocument();
    expect(within(roster).getByText(/Emissary Taivra/)).toBeInTheDocument();
  });

  it("shows no quote in a DS faction's band (lore quote only, kept for the roster)", () => {
    const dsPlayer: IntroPlayer = {
      id: "p-ds",
      name: "Dana",
      faction: faction({
        id: "augers",
        name: "Augurs of Ilyxum",
        source: "ds",
      }),
      color: null,
      isBot: false,
      difficulty: null,
    };
    render(<GameIntro players={[dsPlayer]} onFinish={() => undefined} />);
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    const region = screen.getByRole("region", { name: "Augurs of Ilyxum" });
    expect(within(region).queryAllByRole("blockquote")).toHaveLength(0);
    expect(
      within(region).getByRole("heading", { name: "Augurs of Ilyxum" }),
    ).toBeInTheDocument();
  });

  it("resets the portrait fallback chain when the next faction takes the spotlight", () => {
    render(<GameIntro players={PLAYERS} onFinish={() => undefined} />);
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    const first = screen.getByRole("region", {
      name: "The Ghosts of Creuss",
    });
    // Exhaust every portrait candidate of the first faction.
    let portrait = first.querySelector<HTMLImageElement>(
      '[aria-hidden="true"] img',
    );
    while (portrait) {
      fireEvent.error(portrait);
      portrait = first.querySelector<HTMLImageElement>(
        '[aria-hidden="true"] img',
      );
    }
    expect(
      first.querySelector('[aria-hidden="true"] img'),
    ).not.toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(19_000);
    });
    const second = screen.getByRole("region", {
      name: "The Emirates of Hacan",
    });
    const nextPortrait = second.querySelector<HTMLImageElement>(
      '[aria-hidden="true"] img',
    );
    expect(nextPortrait).not.toBeNull();
    expect(nextPortrait).toHaveAttribute("src", "/faction_portraits/hacan.png");
  });

  it("reduced motion settles all cards at once with no spotlight region", () => {
    motion.reduced = true;
    render(<GameIntro players={PLAYERS} onFinish={() => undefined} />);

    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    const roster = screen.getByRole("list", {
      name: "Factions in this game",
    });
    expect(within(roster).getAllByRole("listitem")).toHaveLength(2);

    act(() => {
      vi.advanceTimersByTime(30_000);
    });
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
  });

  it("shows the homes of the Saar in their own shapes and drops a failed shaped planet", () => {
    const saar = {
      ...PLAYERS[0],
      faction: { ...PLAYERS[0].faction, home_planets: ["lisisii", "ragh"] },
    };
    render(<GameIntro players={[saar, PLAYERS[1]]} onFinish={() => undefined} />);
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    const region = screen.getByRole("region", { name: saar.faction.name });
    for (const name of ["Lisis II", "Ragh"]) {
      const globe = within(region).getByRole("img", { name });
      expect(globe).toHaveAttribute("data-shaped");
      expect(globe.innerHTML).toContain("polygon(");
    }
    fireEvent.error(
      within(region).getByRole("img", { name: "Ragh" }).querySelector("img")!,
    );
    // First error falls back to the original tile; the second drops the planet.
    const ragh = within(region).getByRole("img", { name: "Ragh" }).querySelector("img")!;
    expect(ragh).toHaveAttribute("src", "/static/tiles/11_LisisII.png");
    fireEvent.error(ragh);
    expect(within(region).queryByRole("img", { name: "Ragh" })).not.toBeInTheDocument();
    expect(within(region).getByRole("img", { name: "Lisis II" })).toBeInTheDocument();
  });

  it("shows the home of the Last Bastion: a round planet and its station in its own shape", () => {
    const bastion = {
      ...PLAYERS[0],
      faction: { ...PLAYERS[0].faction, home_planets: ["ordinian", "revelation"] },
    };
    render(<GameIntro players={[bastion, PLAYERS[1]]} onFinish={() => undefined} />);
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    const region = screen.getByRole("region", { name: bastion.faction.name });
    const planet = within(region).getByRole("img", { name: "Ordinian" });
    expect(planet).not.toHaveAttribute("data-shaped");
    expect(planet.innerHTML).not.toContain("polygon(");
    const station = within(region).getByRole("img", { name: "Revelation" });
    expect(station).toHaveAttribute("data-shaped");
    expect(station.innerHTML).toContain("polygon(");
  });

  it("caps a globe after load so the tile art is never upscaled past 1.25x", () => {
    render(<GameIntro players={PLAYERS} onFinish={() => undefined} />);
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    const region = screen.getByRole("region", { name: "The Ghosts of Creuss" });
    const globe = within(region).getByRole("img", { name: "Creuss" });
    const img = globe.querySelector("img")!;
    expect(globe).toHaveStyle({ width: "152px" });
    // Creuss tile art is 416 px wide: a 76 px radius would be a 1.41x upscale of
    // the planet (radius 60 * 0.9 fill) -> capped at floor(1.25 * 54) = 67.
    Object.defineProperty(img, "naturalWidth", {
      value: 416,
      configurable: true,
    });
    fireEvent.load(img);
    expect(globe).toHaveStyle({ width: "134px", height: "134px" });
    // A larger file keeps the full size.
    Object.defineProperty(img, "naturalWidth", { value: 520 });
    fireEvent.load(img);
    expect(globe).toHaveStyle({ width: "152px" });
  });

  it("reopens a faction's band from its roster card and closes it on Esc", () => {
    const onFinish = vi.fn();
    render(<GameIntro players={PLAYERS} onFinish={onFinish} />);
    act(() => {
      vi.advanceTimersByTime(3000 + 2 * 19_000);
    });
    const roster = screen.getByRole("list", { name: "Factions in this game" });
    expect(screen.queryByRole("region")).not.toBeInTheDocument();

    const hacanCard = within(roster).getByRole("button", {
      name: "Show The Emirates of Hacan",
    });
    fireEvent.click(hacanCard);
    expect(hacanCard).toHaveAttribute("aria-pressed", "true");
    const band = screen.getByRole("region", { name: "The Emirates of Hacan" });
    expect(within(band).getAllByRole("img")).toHaveLength(3);
    // The roster stays on screen under the band (nothing is swapped out).
    expect(
      screen.getByRole("list", { name: "Factions in this game" }),
    ).toBeInTheDocument();

    // Another card switches the band.
    fireEvent.click(
      within(roster).getByRole("button", { name: "Show The Ghosts of Creuss" }),
    );
    expect(
      screen.queryByRole("region", { name: "The Emirates of Hacan" }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "The Ghosts of Creuss" }),
    ).toBeInTheDocument();

    // Esc closes the band, not the intro.
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(onFinish).not.toHaveBeenCalled();

    // Enter on a focused card is the card's own click, not "end the intro".
    fireEvent.keyDown(hacanCard, { key: "Enter" });
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(onFinish).not.toHaveBeenCalled();

    // Clicking the same card again closes it; Esc with nothing open ends the intro.
    fireEvent.click(hacanCard);
    fireEvent.click(hacanCard);
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    act(() => {
      vi.advanceTimersByTime(700);
    });
    expect(onFinish).toHaveBeenCalledTimes(1);
  });

  it("closes a reopened band with its Close button (click, or Enter without ending the intro)", () => {
    const onFinish = vi.fn();
    motion.reduced = true;
    render(<GameIntro players={PLAYERS} onFinish={onFinish} />);
    fireEvent.click(
      screen.getByRole("button", { name: "Show The Emirates of Hacan" }),
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Close The Emirates of Hacan" }),
    );
    expect(screen.queryByRole("region")).not.toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: "Show The Ghosts of Creuss" }),
    );
    const close = screen.getByRole("button", {
      name: "Close The Ghosts of Creuss",
    });
    // Keyboard: Enter on the focused Close button is that button's click
    // (simulated here), never the window "end the intro" shortcut.
    fireEvent.keyDown(close, { key: "Enter" });
    fireEvent.click(close);
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    expect(onFinish).not.toHaveBeenCalled();
  });

  it("reopens a band instantly under reduced motion", () => {
    motion.reduced = true;
    render(<GameIntro players={PLAYERS} onFinish={() => undefined} />);
    fireEvent.click(
      screen.getByRole("button", { name: "Show The Ghosts of Creuss" }),
    );
    expect(
      screen.getByRole("region", { name: "The Ghosts of Creuss" }),
    ).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
  });

  it("Skip calls onFinish at any time", () => {
    const onFinish = vi.fn();
    render(<GameIntro players={PLAYERS} onFinish={onFinish} />);

    fireEvent.click(screen.getByRole("button", { name: "Skip" }));
    act(() => {
      vi.advanceTimersByTime(700);
    });
    expect(onFinish).toHaveBeenCalledTimes(1);
  });

  it("cleans up spotlight timers under StrictMode (no doubled schedule)", () => {
    const add = vi.spyOn(window, "addEventListener");
    const remove = vi.spyOn(window, "removeEventListener");
    const keydownNet = () =>
      add.mock.calls.filter(([type]) => type === "keydown").length -
      remove.mock.calls.filter(([type]) => type === "keydown").length;
    render(
      <StrictMode>
        <GameIntro players={PLAYERS} onFinish={() => undefined} />
      </StrictMode>,
    );
    // 1 narrator timeout + 2 spotlight starts + 1 settle timeout.
    expect(vi.getTimerCount()).toBe(4);
    // Exactly one window keydown listener stays after the double mount.
    expect(keydownNet()).toBe(1);
    add.mockRestore();
    remove.mockRestore();

    act(() => {
      vi.advanceTimersByTime(3000);
    });
    expect(
      screen.getByRole("region", { name: "The Ghosts of Creuss" }),
    ).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(19_000);
    });
    expect(
      screen.getByRole("region", { name: "The Emirates of Hacan" }),
    ).toBeInTheDocument();
  });
});
