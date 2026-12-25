import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CommandCounter } from "./CommandCounter";

describe("CommandCounter", () => {
  it("draws the sharper token at the size of the original file", () => {
    render(<CommandCounter colorAlias="blu" />);
    const token = screen.getByRole("img", { name: "command command token" });
    expect(token).toHaveAttribute("src", "/static/tokens_hd/command_token/command_blu.webp");
    expect(token).toHaveAttribute("width", "85");
    expect(token).toHaveAttribute("height", "75");
  });

  it("fluid fills its wrapper instead", () => {
    render(<CommandCounter colorAlias="blu" fluid />);
    expect(screen.getByRole("img", { name: "command command token" })).toHaveStyle({ width: "100%", height: "auto" });
  });
});
