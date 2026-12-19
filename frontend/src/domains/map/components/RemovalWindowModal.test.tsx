import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { RemovalWindowModal } from "./RemovalWindowModal";

it("describes the removal dialog with the explanation below the choices", () => {
  render(
    <RemovalWindowModal
      title="Fleet pool exceeded"
      viewKey="fleet"
      player={undefined}
      fallbackName="Player"
      systemName="Home"
      position={null}
      intro={<>Return <b>one ship</b> to your reinforcements.</>}
      items={[]}
      locationNoun="in system"
      unitNoun="ship"
      evaluate={() => ({ status: "over", overText: "Remove one.", exactText: "Fits." })}
      remaining={1}
      checkNoun="fleet pool"
      onConfirm={() => Promise.resolve()}
    />,
  );
  expect(screen.getByRole("dialog", { name: "Fleet pool exceeded" }))
    .toHaveAccessibleDescription("Return one ship to your reinforcements.");
});
