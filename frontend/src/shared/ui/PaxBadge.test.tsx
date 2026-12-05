import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PaxBadge } from "./PaxBadge";

describe("PaxBadge", () => {
  it("renders the PAX 1.0 chip for a PAX game", () => {
    render(<PaxBadge pax />);
    expect(screen.getByText("PAX 1.0")).toBeVisible();
  });

  it("renders nothing in an official game", () => {
    render(<PaxBadge pax={false} />);
    expect(screen.queryByText("PAX 1.0")).toBeNull();
  });
});
