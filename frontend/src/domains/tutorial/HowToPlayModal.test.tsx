import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NETWORK_ME_KEY } from "@/domains/network/useNetworkMe";
import { useTrainingGameStore } from "@/domains/setup/trainingGameStore";
import { HowToPlayModal } from "./HowToPlayModal";
import { TOUR_CHAPTERS, tourChapter } from "./tourSteps";
import { CHAPTERS } from "./tutorialContent";
import { useTutorialStore } from "./tutorialStore";

/** The guide asks who is at this browser: the training game only exists for the host. */
function renderGuide(host = true, network = false) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  });
  client.setQueryData(NETWORK_ME_KEY, {
    network,
    authenticated: true,
    player_id: null,
    host,
  });
  return render(
    <QueryClientProvider client={client}>
      <HowToPlayModal />
    </QueryClientProvider>,
  );
}

beforeEach(() => act(() => useTutorialStore.setState({ tourReady: true, tourDone: [] })));

afterEach(() =>
  act(() => {
    useTutorialStore.getState().closeGuide();
    useTutorialStore.getState().endTour();
  }),
);

describe("HowToPlayModal", () => {
  it("is closed until a chapter is opened", () => {
    renderGuide();
    expect(screen.queryByRole("heading", { name: CHAPTERS[0].title })).toBeNull();
  });

  it("opens on the requested chapter and walks with Next / Previous", async () => {
    const user = userEvent.setup();
    act(() => useTutorialStore.getState().openGuide("strategy"));
    renderGuide();
    expect(screen.getByRole("heading", { name: "Strategy phase" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^Next: Action phase/ }));
    expect(screen.getByRole("heading", { name: "Action phase" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Previous/ }));
    expect(screen.getByRole("heading", { name: "Strategy phase" })).toBeInTheDocument();
  });

  it("chapter list jumps straight to a chapter", async () => {
    const user = userEvent.setup();
    act(() => useTutorialStore.getState().openGuide());
    renderGuide();
    const toc = screen.getByRole("navigation", { name: "Chapters" });
    await user.click(within(toc).getByRole("button", { name: /Combat/ }));
    expect(screen.getByRole("heading", { name: "Combat" })).toBeInTheDocument();
  });

  it("Restart tour closes the guide and starts the screen tour at step 1", async () => {
    const user = userEvent.setup();
    act(() => useTutorialStore.getState().openGuide("combat"));
    renderGuide();
    await user.click(screen.getByRole("button", { name: /Restart tour/ }));
    expect(useTutorialStore.getState().chapter).toBeNull();
    expect(useTutorialStore.getState().tour).toEqual({ chapter: "board", step: 0 });
  });

  it("lists the tour chapters, ticks the finished ones and plays the one clicked", async () => {
    const user = userEvent.setup();
    act(() => useTutorialStore.setState({ tourDone: ["board"] }));
    act(() => useTutorialStore.getState().openGuide("tour"));
    renderGuide();
    const list = screen.getByRole("list", { name: "Tour chapters" });
    expect(within(list).getAllByRole("button")).toHaveLength(TOUR_CHAPTERS.length);
    expect(within(list).getByRole("button", { name: "The board, finished" })).toBeInTheDocument();
    await user.click(within(list).getByRole("button", { name: "The pages" }));
    expect(useTutorialStore.getState().chapter).toBeNull();
    expect(useTutorialStore.getState().tour).toEqual({ chapter: "tabs", step: 0 });
  });

  it("Show me plays the tour chapter that belongs to a guide chapter", async () => {
    const user = userEvent.setup();
    act(() => useTutorialStore.getState().openGuide("pieces"));
    renderGuide();
    await user.click(screen.getByRole("button", { name: "Show me: Your pieces" }));
    expect(useTutorialStore.getState().tour).toEqual({ chapter: "pieces", step: 0 });
  });

  it("offers no tour where there is no game (main menu)", () => {
    act(() => useTutorialStore.setState({ tourReady: false }));
    act(() => useTutorialStore.getState().openGuide("pieces"));
    renderGuide();
    expect(screen.queryByRole("button", { name: /Show me/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Restart tour/ })).toBeNull();
    act(() => useTutorialStore.getState().openGuide("tour"));
    expect(screen.getByRole("button", { name: "The board" })).toBeDisabled();
  });

  it("starts a training game from the goal chapter and closes the guide", async () => {
    const user = userEvent.setup();
    const request = vi.fn();
    act(() => {
      useTrainingGameStore.setState({ request });
      useTutorialStore.getState().openGuide("goal");
    });
    renderGuide();
    await user.click(screen.getByRole("button", { name: "Training game" }));
    expect(useTutorialStore.getState().chapter).toBeNull();
    expect(request).toHaveBeenCalledTimes(1);
  });

  it("offers no training game to a visitor on somebody else's server", () => {
    act(() => useTutorialStore.getState().openGuide("goal"));
    renderGuide(false, true);
    expect(screen.queryByRole("button", { name: "Training game" })).toBeNull();
  });
});

describe("guide content", () => {
  const texts = CHAPTERS.flatMap((c) => [c.intro, ...c.points, c.hint ?? ""]).join("\n");

  it("says how to zoom: Ctrl + wheel, the wheel alone scrolls", () => {
    expect(texts).not.toMatch(/scroll (to|or press) /i);
    expect(texts).toMatch(/Hold Ctrl and turn the wheel to zoom/);
  });

  it("names every tab and every key of the shortcuts list", () => {
    for (const tab of ["Map", "Objectives", "General", "Player", "Players"]) {
      expect(CHAPTERS.find((c) => c.id === "tabs")?.points.some((p) => p.startsWith(`${tab}:`))).toBe(true);
    }
    const keys = CHAPTERS.find((c) => c.id === "shortcuts")?.points.join(" ") ?? "";
    for (const key of ["1 to 8", "[ and ]", "G:", "B or Home", "+ and -", "Ctrl + wheel", "0:", "Y, T, A, P, O", "/ or Ctrl + F", "Shift + Enter", "H:", "Esc:", "?:"]) {
      expect(keys).toContain(key);
    }
  });

  it("unique chapters, and Show me leads to existing tour chapters", () => {
    expect(new Set(CHAPTERS.map((c) => c.id)).size).toBe(CHAPTERS.length);
    const linked = CHAPTERS.flatMap((c) => c.tours ?? []);
    for (const id of linked) expect(tourChapter(id).id).toBe(id);
    expect(new Set(linked).size).toBe(TOUR_CHAPTERS.length);
  });
});
