import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { getPlanetData } from "@/entities/lookup/planets";
import { TradeSummary, dealTermText, isEmptySide } from "./transactionItems";
import { EMPTY_SIDE } from "./TradingTable";

describe("binding deal terms on the trading table (RULES.md 47.7)", () => {
  it("each term reads as plain English with full names", () => {
    const planet = getPlanetData("mr")?.name ?? "";
    expect(dealTermText({ kind: "sleeper", planet: "mr", source: "supply" }, (id) => id)).toBe(
      `Allows a sleeper token on ${planet} (binding)`,
    );
    expect(dealTermText({ kind: "promissory", note: "x" }, () => "Ceasefire")).toBe(
      "Plays Ceasefire now (binding)",
    );
  });

  it("a side with only a deal term is not empty and shows the term", () => {
    const side = { ...EMPTY_SIDE, dealTerms: [{ kind: "sleeper", planet: "mr" }] };
    expect(isEmptySide(side)).toBe(false);
    expect(isEmptySide(EMPTY_SIDE)).toBe(true);
    render(<TradeSummary title="You give" side={side} />);
    const summary = screen.getByRole("region", { name: "You give" });
    expect(summary).toHaveTextContent(/Allows a sleeper token on .+ \(binding\)/);
    expect(summary).not.toHaveTextContent("Nothing");
  });
});
