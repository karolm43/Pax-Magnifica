import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ComponentUseModal } from "./ComponentUseModal";

vi.mock("@/domains/game-shell/components/ActivityPanel/RecentActivity", () => ({ RecentActivity: () => null }));

const form = (over: boolean, onUse: () => Promise<void> = () => Promise.resolve(), onClose = vi.fn()) => (
  <MemoryRouter>
    <ComponentUseModal
      title="Direct Hit" kind="Action card" loading={false} error={null} text="Destroy that ship." inputs={[]}
      useLabel="Play card" onUse={onUse} onClose={onClose} over={over}
    />
  </MemoryRouter>
);
const OVER = "The reaction window is over. Nothing was played.";

describe("a form whose reaction window ended (T-0908)", () => {
  it("says so, cannot be played any more and can be closed", () => {
    const onClose = vi.fn();
    const view = render(form(false, undefined, onClose));
    expect(screen.getByRole("button", { name: /^Play card/ })).toBeEnabled();
    expect(screen.queryByText(OVER)).toBeNull();
    view.rerender(form(true, undefined, onClose));
    expect(screen.getByText(OVER)).toBeVisible();
    expect(screen.getByRole("button", { name: /^Play card/ })).toBeDisabled();
    fireEvent.click(screen.getByText(/^Close/));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("the own play ends the window before its answer is here: no word about it", async () => {
    let answer = () => {};
    const onUse = () => new Promise<void>((resolve) => (answer = resolve));
    const view = render(form(false, onUse));
    fireEvent.click(screen.getByRole("button", { name: /^Play card/ }));
    view.rerender(form(true, onUse));
    expect(screen.queryByText(OVER)).toBeNull();
    await act(async () => {
      answer();
      await Promise.resolve();
    });
  });
});
