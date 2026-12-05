import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PaxBadge } from "./PaxBadge";

describe("PaxBadge", () => {
  it("renders the PAX icon and the PAX 1.0 name for a PAX game", () => {
    render(<PaxBadge pax />);
    expect(screen.getByText("PAX 1.0")).toBeVisible();
    const badge = screen.getByLabelText("PAX 1.0 game");
    expect(badge.querySelector("svg [data-part='hex']")).not.toBeNull();
  });

  it("renders nothing in an official game", () => {
    render(<PaxBadge pax={false} />);
    expect(screen.queryByText("PAX 1.0")).toBeNull();
  });
});
