import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { PaxBadge } from "./PaxBadge";

describe("PaxBadge", () => {
  it("renders the PAX icon and the PAX name for a PAX game", () => {
    render(<PaxBadge pax />);
    expect(screen.getByText(PAX_VERSION_LABEL)).toBeVisible();
    const badge = screen.getByLabelText(`${PAX_VERSION_LABEL} game`);
    expect(badge.querySelector("svg [data-part='hex']")).not.toBeNull();
  });

  it("renders nothing in an official game", () => {
    render(<PaxBadge pax={false} />);
    expect(screen.queryByText(PAX_VERSION_LABEL)).toBeNull();
  });
});
