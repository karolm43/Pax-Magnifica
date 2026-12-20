import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SceneHeading } from "./SceneHeading";

describe("SceneHeading", () => {
  it("renders the scene skin: title + subtitle, spacer centre, player then actions", () => {
    render(
      <SceneHeading icon={<svg aria-hidden="true" />} title="Invasion" subtitle="000 · Lodor" who="Sol" whoTitle="Active player">
        <button type="button">Hide</button>
      </SceneHeading>,
    );
    const header = screen.getByRole("banner");
    expect(header).toHaveAttribute("data-scene-heading");
    const [titleCol, centre, actions] = Array.from(header.children);
    expect(titleCol.textContent).toBe("Invasion000 · Lodor");
    expect(titleCol.querySelector("small")?.textContent).toBe("000 · Lodor");
    expect(centre).toHaveAttribute("aria-hidden", "true");
    expect(within(actions as HTMLElement).getByTitle("Active player").textContent).toBe("Sol");
    expect(actions.lastElementChild).toBe(screen.getByRole("button", { name: "Hide" }));
  });

  it("omits the player chip and subtitle when absent", () => {
    render(
      <SceneHeading icon={null} title="Space Combat">
        <button type="button">Hide</button>
      </SceneHeading>,
    );
    const header = screen.getByRole("banner");
    expect(header.querySelector("small")).toBeNull();
    expect(header.children[2].children).toHaveLength(1);
  });
});
