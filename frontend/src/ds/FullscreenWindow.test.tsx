import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { FullscreenWindow } from "./FullscreenWindow";

function Host() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button onClick={() => setOpen(true)}>Open window</button>
      {open && (
        <FullscreenWindow label="Production in Mecatol Rex" data-fullscreen-overlay="">
          <button onClick={() => setOpen(false)}>Done</button>
        </FullscreenWindow>
      )}
    </>
  );
}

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
});
