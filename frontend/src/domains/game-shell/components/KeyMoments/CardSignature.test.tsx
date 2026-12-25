import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { CardSignature } from "./CardSignature";
import { MAXIMUM_RETURN, SIGNATURE_FX, type CardFxRecipe } from "./signatureFx";

// Only the real note may contain print. Isolate what the animation itself adds.
vi.mock("@/domains/player/components/PromissoryNote", () => ({ PromissoryNote: () => null }));

const cards = [...Object.values(SIGNATURE_FX), MAXIMUM_RETURN]
  .flatMap(({ recipe }) => "card" in recipe ? [recipe] : []);

it.each(cards)("$mark leaves its words in the accessible name only", (recipe) => {
  render(<CardSignature recipe={recipe} player="Sol" />);
  const stage = screen.getByRole("status", { name: /Sol/ });
  expect(stage.querySelector("text")).toBeNull();
  expect(stage.textContent).toBe("");
});

it.each([
  ["silver", "rolled 10", undefined, /1 VP/, "victory"],
  ["silver", "rolled 7", undefined, /Home system purged/, "broken-hex"],
  ["shard", undefined, "Yin", /takes it from Yin/, "empty-throne"],
  ["shard", undefined, undefined, /Sol \+1 VP/, "victory"],
] as const)("%s draws the outcome even without motion (%s, %s)", (mark, detail, other, name, part) => {
  const recipe: CardFxRecipe = { card: true, mark, ms: 3000 };
  render(<CardSignature recipe={recipe} player="Sol" detail={detail} other={other} />);
  const stage = screen.getByRole("status", { name });
  expect(stage.querySelector(`[data-part="${part}"] path`)).toBeInTheDocument();
  if (!other) expect(stage.querySelector("[data-part='empty-throne']")).toBeNull();
  expect(stage.textContent).toBe("");
});
