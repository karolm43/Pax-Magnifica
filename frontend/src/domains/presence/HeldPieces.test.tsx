import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { HeldPieces, MIN_HELD_PX, heldPiecePx } from "./HeldPieces";
import type { HeldPiece } from "./heldStore";

vi.mock("@/state/useGameContext", () => ({ useGameData: () => undefined }));

const unit = (id: string, count: number): HeldPiece => ({ kind: "unit", id, count });
const show = (pieces: HeldPiece[]) =>
  render(<HeldPieces pieces={pieces} faction="sol" colorAlias="red" />);

describe("HeldPieces", () => {
  it("draws every held unit as its sprite in the owner's colour", () => {
    show([unit("cv", 2)]);
    const sprites = screen.getAllByRole("img");
    expect(sprites).toHaveLength(2);
    expect(sprites[0]).toHaveStyle({ backgroundImage: expect.stringContaining("red") as string });
    expect(screen.queryByText("2")).toBeNull();
  });

  it("shows one sprite per type with a number when there are more than five", () => {
    show([unit("cv", 1), unit("ff", 5)]);
    expect(screen.getAllByRole("img")).toHaveLength(2);
    expect(screen.getByText("5")).toBeInTheDocument();
  });

  it("never draws more than five sprites and counts the rest", () => {
    show(["ws", "fs", "dn", "cv", "ca", "dd", "ff"].map((id) => unit(id, 1)));
    expect(screen.getAllByRole("img")).toHaveLength(5);
    expect(screen.getByText("+2")).toBeInTheDocument();
  });

  it("draws the command token with the existing component", () => {
    show([{ kind: "token", id: "tactic", count: 1 }]);
    expect(screen.getByRole("img", { name: /command token/ })).toBeInTheDocument();
  });

  it("follows the map zoom but stays readable when zoomed out", () => {
    expect(heldPiecePx(unit("cv", 1), 0.4)).toBe(MIN_HELD_PX);
    expect(heldPiecePx(unit("ff", 1), 0.4)).toBe(MIN_HELD_PX);
    expect(heldPiecePx(unit("cv", 1), 2)).toBeGreaterThan(heldPiecePx(unit("cv", 1), 1));
  });
});
