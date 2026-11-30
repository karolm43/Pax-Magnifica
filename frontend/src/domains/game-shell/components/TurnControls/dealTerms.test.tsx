import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import type { DealTerm, DealTermOffer } from "@/api/useBoardEditor";
import { describe, expect, it } from "vitest";
import { getPlanetData } from "@/entities/lookup/planets";
import { TradeSummary, dealTermText, isEmptySide } from "./transactionItems";
import { DealTermOfferRow, EMPTY_SIDE } from "./TradingTable";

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

  it("decision-moment terms: Space Cannon and votes (R_deals notes 3.2, 3.4)", () => {
    const name = (id: string) => (id === "p1" ? "The Federation of Sol" : id);
    expect(dealTermText({ kind: "space_cannon", fire: false }, (id) => id, name)).toBe(
      "Does not fire Space Cannon now (binding)",
    );
    expect(
      dealTermText({ kind: "space_cannon", fire: true, target: "p1" }, (id) => id, name),
    ).toBe("Fires Space Cannon at The Federation of Sol now (binding)");
    expect(dealTermText({ kind: "vote", agenda: "a", abstain: true }, (id) => id, name)).toBe(
      "Abstains from voting now (binding)",
    );
    expect(
      dealTermText(
        { kind: "vote", agenda: "a", outcome_kind: "for_against", outcome: "against" },
        (id) => id,
        name,
      ),
    ).toBe("Casts all votes for Against now (binding)");
    expect(
      dealTermText({ kind: "vote", agenda: "a", outcome_kind: "player", outcome: "p1" }, (id) => id, name),
    ).toBe("Casts all votes for The Federation of Sol now (binding)");
    const planet = getPlanetData("mr")?.name ?? "";
    expect(
      dealTermText({ kind: "vote", agenda: "a", outcome_kind: "planet", planet: "mr" }, (id) => id),
    ).toBe(`Casts all votes for ${planet} now (binding)`);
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

  it("two offers of one kind toggle independently (fire vs. do not fire)", () => {
    const offers: DealTermOffer[] = [
      {
        kind: "space_cannon",
        label: "Do not fire Space Cannon now",
        term: { kind: "space_cannon", fire: false },
      },
      {
        kind: "space_cannon",
        label: "Fire Space Cannon at Sol now",
        term: { kind: "space_cannon", fire: true, target: "p1" },
      },
    ];
    let latest: DealTerm[] = [];
    function Editor() {
      const [terms, setTerms] = useState<DealTerm[]>([]);
      latest = terms;
      return (
        <>
          {offers.map((offer) => (
            <DealTermOfferRow
              key={offer.label}
              offer={offer}
              terms={terms}
              disabled={false}
              onChange={setTerms}
            />
          ))}
        </>
      );
    }
    render(<Editor />);
    const fire = screen.getByRole("button", { name: /Fire Space Cannon at Sol now/ });
    const hold = screen.getByRole("button", { name: /Do not fire Space Cannon now/ });
    fireEvent.click(fire);
    expect(fire).toHaveAttribute("aria-pressed", "true");
    expect(hold).toHaveAttribute("aria-pressed", "false");
    expect(latest).toEqual([{ kind: "space_cannon", fire: true, target: "p1" }]);
  });
});
