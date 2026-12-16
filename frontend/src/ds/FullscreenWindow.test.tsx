import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { FullscreenWindow, SceneShell } from "@/ds";
import shellStyles from "./FullscreenWindow.module.css";

function Host({ scene = false }: { scene?: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button onClick={() => setOpen(true)}>Open window</button>
      {open && (
        <FullscreenWindow
          label="Production in Mecatol Rex"
          data-fullscreen-overlay=""
          {...(scene
            ? { layout: "scene" as const, sceneZ: "var(--z-exploration-overlay)" }
            : {})}
        >
          <button onClick={() => setOpen(false)}>Done</button>
        </FullscreenWindow>
      )}
    </>
  );
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("SceneShell", () => {
  it("keeps the panel and scroll cue mounted inside the caller's visibility boundary", async () => {
    vi.spyOn(HTMLElement.prototype, "scrollHeight", "get").mockReturnValue(800);
    vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(200);
    const scene = (hidden: boolean) => (
      <div hidden={hidden}>
        <SceneShell label="Research" sceneZ="var(--z-exploration-overlay)">
          <input aria-label="Filter" />
        </SceneShell>
      </div>
    );
    const { rerender } = render(scene(false));
    const dialog = screen.getByRole("dialog", { name: "Research" });
    expect(dialog).toHaveClass(shellStyles.sceneShell);
    expect(dialog.style.getPropertyValue("--scene-z")).toBe("var(--z-exploration-overlay)");
    expect(dialog).not.toHaveAttribute("aria-modal");
    const cue = await screen.findByRole("button", { name: "More below" });
    expect(dialog.lastElementChild).toContainElement(cue);
    const filter = screen.getByRole("textbox", { name: "Filter" });
    rerender(scene(true));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(filter).toBeInTheDocument();
    rerender(scene(false));
    expect(screen.getByRole("textbox", { name: "Filter" })).toBe(filter);
  });
});

describe("FullscreenWindow", () => {
  it("is a named modal dialog, Esc does not dismiss it, focus returns to the opener on unmount", async () => {
    const user = userEvent.setup();
    render(<Host />);
    const opener = screen.getByRole("button", { name: "Open window" });
    await user.click(opener);

    const dialog = await screen.findByRole("dialog", { name: "Production in Mecatol Rex" });
    expect(dialog).toHaveAttribute("data-fullscreen-overlay");

    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog", { name: "Production in Mecatol Rex" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Done" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(opener);
  });

  // T-0529: the scene shell is opt-in - the default window keeps the caller's layout untouched.
  it("without layout=scene renders no shell class and no More below cue", async () => {
    const user = userEvent.setup();
    render(<Host />);
    await user.click(screen.getByRole("button", { name: "Open window" }));
    const dialog = await screen.findByRole("dialog", { name: "Production in Mecatol Rex" });
    expect(dialog.className.split(" ")).not.toContain(shellStyles.sceneShell);
    expect(screen.queryByRole("button", { name: "More below" })).toBeNull();
  });

  it("with layout=scene renders the shell class, the --scene-z layer and the More below cue when scrollable", async () => {
    // jsdom has no layout: stub the scroll geometry the way MoreBelow.test.tsx does.
    let scrollTop = 0;
    const proto = HTMLElement.prototype;
    vi.spyOn(proto, "scrollHeight", "get").mockReturnValue(1000);
    vi.spyOn(proto, "clientHeight", "get").mockReturnValue(200);
    vi.spyOn(proto, "scrollTop", "get").mockImplementation(() => scrollTop);
    vi.spyOn(proto, "scrollTop", "set").mockImplementation((value: number) => {
      scrollTop = value;
    });

    const user = userEvent.setup();
    render(<Host scene />);
    await user.click(screen.getByRole("button", { name: "Open window" }));
    const dialog = await screen.findByRole("dialog", { name: "Production in Mecatol Rex" });
    expect(dialog.className.split(" ")).toContain(shellStyles.sceneShell);
    expect(dialog.style.getPropertyValue("--scene-z")).toBe("var(--z-exploration-overlay)");

    const cue = await screen.findByRole("button", { name: "More below" });
    fireEvent.click(cue);
    // jsdom has no element scrollBy: useMoreBelow falls back to scrollTop (70% of the shell).
    expect(scrollTop).toBe(140);
  });

  // The browser visual check (T-0529) measured dy -29px: the global
  // `[data-fullscreen-overlay]` rule in styles/overlays.css reserves the hand dock's height at
  // the bottom and outranks the shell's `padding: 20px`. Both sides now derive from the one
  // `--hand-dock-clear` token (dock height + 12px bottom; free-area top + the same token), so
  // the panel stays centred in the free area for any published dock height - never re-hardcode
  // the literal reserve here (reviewer, attempt 3).
  it("clears the top bar and banner slot by the hand-dock token, matching the bottom reserve", () => {
    const css = readFileSync(resolve(__dirname, "FullscreenWindow.module.css"), "utf-8");
    expect(css).toMatch(
      /padding-top:\s*max\([^)]*var\(--map-viewport-top, 0px\) \+ var\(--hand-dock-clear, 54px\)\)/,
    );
    expect(css).toMatch(
      /padding-top:\s*max\([\s\S]*?var\(--banner-slot-h, 0px\) \+ var\(--hand-dock-clear, 54px\)\)/,
    );
    expect(css).toMatch(/padding-bottom:\s*calc\(var\(--hand-dock-clear, 54px\) \+ 12px\)/);
    expect(css).not.toMatch(/\+ 54px\)/);
    const overlays = readFileSync(resolve(__dirname, "../styles/overlays.css"), "utf-8");
    expect(overlays).toMatch(
      /\[data-fullscreen-overlay\]\[data-fullscreen-overlay\]\s*\{\s*padding-bottom:\s*calc\(var\(--hand-dock-clear, 54px\) \+ 12px\)/,
    );
    expect(overlays).not.toMatch(/padding-bottom:\s*66px/);
  });
});
