import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { DraggablePill } from "./DraggablePill";

describe("DraggablePill", () => {
  beforeAll(() => {
    // jsdom nie ma PointerEvent - bez niego zdarzenie gubi współrzędne kursora.
    window.PointerEvent ??= MouseEvent as unknown as typeof PointerEvent;
  });
  beforeEach(() => localStorage.clear());
  afterEach(() => {
    document.querySelectorAll("[data-blocking-scene]").forEach((el) => el.remove());
  });

  it("klik przywraca okno, przeciągnięcie przesuwa pigułkę bez przywracania", () => {
    const restore = vi.fn();
    render(
      <DraggablePill storageKey="t.pill" className="pill" title="Show decisions" onRestore={restore}>
        Decisions
      </DraggablePill>,
    );
    const pill = screen.getByRole("button", { name: "Decisions" });
    fireEvent.pointerDown(pill, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.pointerMove(window, { clientX: 200, clientY: 150 });
    fireEvent.pointerUp(window);
    fireEvent.click(pill, { clientX: 200, clientY: 150 });
    expect(restore).not.toHaveBeenCalled();
    expect(pill.style.position).toBe("fixed");
    expect(localStorage.getItem("t.pill")).not.toBeNull();

    fireEvent.pointerDown(pill, { button: 0, clientX: 200, clientY: 150 });
    fireEvent.pointerUp(window);
    fireEvent.click(pill, { clientX: 201, clientY: 150 });
    expect(restore).toHaveBeenCalledTimes(1);
  });

  it("is inert while a blocking scene is up: aria-disabled and clicks ignored (T-0515)", async () => {
    const restore = vi.fn();
    render(
      <DraggablePill storageKey="t.scene-pill" className="pill" title="Show decisions" onRestore={restore}>
        Decisions
      </DraggablePill>,
    );
    const pill = screen.getByRole("button", { name: "Decisions" });
    expect(pill).not.toHaveAttribute("aria-disabled");

    const scene = document.createElement("div");
    scene.setAttribute("data-blocking-scene", "");
    await act(async () => {
      document.body.append(scene);
      await Promise.resolve();
    });
    expect(pill).toHaveAttribute("aria-disabled", "true");
    // No drag starts under a scene either: pointer down + a long move must neither
    // move the pill nor store its position.
    fireEvent.pointerDown(pill, { button: 0, clientX: 10, clientY: 10 });
    fireEvent.pointerMove(window, { clientX: 200, clientY: 150 });
    fireEvent.pointerUp(window);
    expect(pill.style.position).toBe("");
    expect(localStorage.getItem("t.scene-pill")).toBeNull();
    fireEvent.click(pill, { clientX: 200, clientY: 150 });
    expect(restore).not.toHaveBeenCalled();

    await act(async () => {
      scene.remove();
      await Promise.resolve();
    });
    expect(pill).not.toHaveAttribute("aria-disabled");
    fireEvent.click(pill);
    expect(restore).toHaveBeenCalledTimes(1);
  });
});
