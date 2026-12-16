import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type Opening from "./BootOpening";

let BootOpening: typeof Opening;
const motion = vi.hoisted(() => ({ reduced: false }));
vi.mock("@/shared/motion/motionPolicy", () => ({ useReducedMotion: () => motion.reduced }));

beforeEach(async () => {
  vi.resetModules();
  motion.reduced = false;
  BootOpening = (await import("./BootOpening")).default;
  vi.useFakeTimers();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const retry = vi.fn();
function opening(ready = true, error = false) {
  return (
    <BootOpening ready={ready} error={error} onRetry={retry}>
      <nav>Menu</nav>
    </BootOpening>
  );
}
const advance = (ms: number) => act(() => { vi.advanceTimersByTime(ms); });

it("skips to the menu and does not replay on a cached route return", () => {
  const first = render(opening());
  fireEvent.click(screen.getByRole("button", { name: "Skip" }));
  expect(screen.getByRole("navigation")).toBeTruthy();
  first.unmount();
  render(opening());
  expect(screen.getByRole("navigation")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.queryByRole("heading")).toBeNull();
  expect(screen.queryByRole("progressbar")).toBeNull();
});

it.each(["Escape", " ", "click"])("skips with %j but still waits for data", (key) => {
  const view = render(opening(false));
  if (key === "click") fireEvent.click(screen.getByRole("heading"));
  else fireEvent.keyDown(window, { key });
  expect(screen.getByRole("progressbar")).toBeTruthy();
  expect(screen.queryByRole("navigation")).toBeNull();
  view.rerender(opening(false, true));
  expect(screen.getByRole("alert").textContent).toContain("Failed to load game data");
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(retry).toHaveBeenCalled();
  view.rerender(opening());
  advance(400);
  expect(screen.getByRole("navigation")).toBeTruthy();
});

it.each([false, true])("plays both credits then fades the same loader (reduced: %s)", (reduced) => {
  motion.reduced = reduced;
  const shot = reduced ? 1550 : 2100;
  render(opening());
  expect(screen.getByRole("heading", { name: "STUDIO ADEPTUS RETARDES" })).toBeTruthy();
  advance(shot);
  expect(screen.getByRole("heading", { name: "SKN JUGOSŁAWIA" })).toBeTruthy();
  advance(shot);
  const loader = screen.getByRole("progressbar");
  advance(800);
  expect(screen.getByRole("navigation")).toBeTruthy();
  expect(screen.getByRole("progressbar")).toBe(loader);
  advance(reduced ? 120 : 400);
  expect(screen.queryByRole("progressbar")).toBeNull();
});
