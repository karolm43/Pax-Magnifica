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
    expect(
      within(first).getByText(/We do not mean to offend the honored ambassador/),
    ).toBeInTheDocument();
    expect(
      within(first).getByText(/Historically, many renowned adventurers/),
    ).toBeInTheDocument();
    expect(within(first).getByText(/Emissary Talvra/)).toBeInTheDocument();
    expect(within(first).getByText("Shaleri Passage")).toBeInTheDocument();
    const terms = within(first).getAllByRole("term");
    expect(terms.map((term) => term.textContent)).toContain("Population");
    expect(within(first).getAllByRole("definition")).toHaveLength(5);
    expect(within(first).getAllByText("Unknown")).toHaveLength(3);
    expect(within(first).getByText("Alice")).toBeInTheDocument();
    expect(within(first).getByText("Human")).toBeInTheDocument();
    const globe = within(first).getByRole("img", { name: "Creuss" });
    const globeImg = globe.querySelector("img");
    expect(globeImg).toHaveAttribute("src", "/static/tiles/51_Creuss.png");
    // Cropped into the globe circle from the tile, not the whole hex.
    expect(globe).toHaveStyle({ width: "152px", height: "152px" });
    expect(globeImg).toHaveStyle({
      width: "485.55555555555554px",
      left: "-213.92592592592592px",
      top: "-150.5925925925926px",
    });

    // 2 players -> 14 s each; after the first slot the second faction appears.
    act(() => {
      vi.advanceTimersByTime(14_000);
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
      vi.advanceTimersByTime(14_000);
    });
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    const roster = screen.getByRole("list", {
      name: "Factions in this game",
    });
    const cards = within(roster).getAllByRole("listitem");
    expect(cards).toHaveLength(2);
    expect(within(roster).getByText("The Ghosts of Creuss")).toBeInTheDocument();
    expect(within(roster).getByText("The Emirates of Hacan")).toBeInTheDocument();
  });

  it("shows a DS faction's lore quote only (no second quote)", () => {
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
    expect(
      within(region).getByText(/Bring no questions to the Cradle/),
    ).toBeInTheDocument();
    expect(within(region).getByText(/The Weaver/)).toBeInTheDocument();
    expect(within(region).getAllByRole("blockquote")).toHaveLength(1);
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
      vi.advanceTimersByTime(14_000);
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
    render(
      <StrictMode>
        <GameIntro players={PLAYERS} onFinish={() => undefined} />
      </StrictMode>,
    );
    // 1 narrator timeout + 2 spotlight starts + 1 settle timeout.
    expect(vi.getTimerCount()).toBe(4);

    act(() => {
      vi.advanceTimersByTime(3000);
    });
    expect(
      screen.getByRole("region", { name: "The Ghosts of Creuss" }),
    ).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(14_000);
    });
    expect(
      screen.getByRole("region", { name: "The Emirates of Hacan" }),
    ).toBeInTheDocument();
  });
});
