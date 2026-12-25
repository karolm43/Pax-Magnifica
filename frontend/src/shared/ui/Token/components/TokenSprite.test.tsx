import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { getTokenSprite } from "../tokenSprites";
import { TokenSprite } from "./TokenSprite";

const custodian = getTokenSprite("token", "custodian")!;

describe("TokenSprite", () => {
  it("draws the sharper copy at the size of the frame", () => {
    render(<TokenSprite sprite={custodian} imagePath="/tokens/token_custodian.png" alt="Custodians" />);
    const token = screen.getByRole("img", { name: "Custodians" });
    expect(token).toHaveClass("token-sprite");
    expect(token).toHaveStyle({ width: "200px", height: "205px" });
    expect(token.style.backgroundImage).toBe("");
    expect(token.querySelector("img")).toHaveAttribute("src", "/static/tokens_hd/tokens/token_custodian.webp");
  });

  it("draws the sheet as before when there is no sharper copy", () => {
    const sprite = getTokenSprite("token", "custvpc1")!;
    render(<TokenSprite sprite={sprite} imagePath="/tokens/token_custvpc1.png" alt="VP" />);
    const token = screen.getByRole("img", { name: "VP" });
    expect(token.querySelector("img")).toBeNull();
    expect(token.style.backgroundImage).toContain("/static/tokens/sheets/tokens-official.webp");
  });

  it("goes back to the sheet when the sharper copy fails to load", () => {
    render(<TokenSprite sprite={custodian} imagePath="/tokens/token_custodian.png" alt="Custodians" />);
    const token = screen.getByRole("img", { name: "Custodians" });
    fireEvent.error(token.querySelector("img")!);
    expect(token.querySelector("img")).toBeNull();
    expect(token.style.backgroundImage).toContain("tokens-official.webp");
    expect(token).toHaveStyle({ width: "200px", height: "205px" });
  });

  it("tries the sharper copy of another picture after a failure", () => {
    const { rerender } = render(<TokenSprite sprite={custodian} imagePath="/tokens/token_custodian.png" alt="Token" />);
    const token = screen.getByRole("img", { name: "Token" });
    fireEvent.error(token.querySelector("img")!);
    rerender(<TokenSprite sprite={getTokenSprite("token", "frontier")!} imagePath="/tokens/token_frontier.png" alt="Token" />);
    expect(token.querySelector("img")).toHaveAttribute("src", "/static/tokens_hd/tokens/token_frontier.webp");
  });
});
