/*
 * Draft table layout (T-0527): the centre tab list hides while there is a
 * single tab, tabs switch when there are several (the Milty block adds
 * Slices/Positions without touching this component), and the pick-order
 * strip slot renders only when given. Queried by ARIA role.
 */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { DraftTable } from "./DraftTable";

function renderTable(tabCount: 1 | 2, withOrderStrip: boolean) {
  return render(
    <DraftTable
      orderStrip={withOrderStrip ? <p>Pick order strip</p> : undefined}
      seats={<p>Seat list</p>}
      tabs={
        tabCount === 1
          ? [{ id: "factions", label: "Factions", content: <p>Factions board</p> }]
          : [
              { id: "factions", label: "Factions", content: <p>Factions board</p> },
              { id: "slices", label: "Slices", content: <p>Slices board</p> },
            ]
      }
      map={<p>Map preview</p>}
      side={<p>Settings and chat</p>}
    />,
  );
}

describe("DraftTable", () => {
  it("hides the tab list with a single centre tab but shows its content", () => {
    renderTable(1, false);

    expect(screen.queryByRole("tab")).toBeNull();
    expect(screen.getByText("Factions board")).toBeVisible();
    expect(screen.getByText("Seat list")).toBeVisible();
    expect(screen.getByText("Map preview")).toBeVisible();
    expect(screen.getByText("Settings and chat")).toBeVisible();
  });

  it("switches centre tabs from the tab list", async () => {
    renderTable(2, false);
    const user = userEvent.setup();

    expect(screen.getByRole("tab", { name: "Factions" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByText("Factions board")).toBeVisible();
    expect(screen.getByText("Slices board")).not.toBeVisible();

    await user.click(screen.getByRole("tab", { name: "Slices" }));

    expect(screen.getByRole("tab", { name: "Slices" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByText("Slices board")).toBeVisible();
    expect(screen.getByRole("tab", { name: "Factions" })).toHaveAttribute(
      "aria-selected",
      "false",
    );
  });

  it("hosts three centre tabs (Factions / Slices / Positions) and switches between them", async () => {
    render(
      <DraftTable
        seats={<p>Seat list</p>}
        tabs={[
          { id: "factions", label: "Factions", content: <p>Factions board</p> },
          { id: "slices", label: "Slices", content: <p>Slices board</p> },
          { id: "positions", label: "Positions", content: <p>Positions board</p> },
        ]}
        map={<p>Map preview</p>}
        side={<p>Settings and chat</p>}
      />,
    );
    const user = userEvent.setup();

    expect(screen.getByRole("tab", { name: "Factions" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Slices" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Positions" })).toBeTruthy();

    await user.click(screen.getByRole("tab", { name: "Positions" }));
    expect(screen.getByText("Positions board")).toBeVisible();
    expect(screen.getByRole("tab", { name: "Positions" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });

  it("renders the order strip only when given", () => {
    const without = renderTable(1, false);
    expect(screen.queryByText("Pick order strip")).toBeNull();
    without.unmount();

    renderTable(1, true);
    expect(screen.getByText("Pick order strip")).toBeVisible();
  });
});
