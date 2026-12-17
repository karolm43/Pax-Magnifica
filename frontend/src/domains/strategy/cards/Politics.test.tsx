import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { getAgenda } from "@/entities/lookup/agendas";
import { getActionCard } from "@/entities/lookup/actionCards";
import type { PromptPlayer, StrategyPrompt } from "../strategyPrompt";
import { PoliticsPrimary } from "./Politics";
import type { PrimaryViewProps } from "./types";

/**
 * T-0438 (docs/audit/2026-12-09/WINDOWS_REVIEW.md item 11, shots 13.1 and 14.1): Politics shows
 * every speaker seat, drawn action card and agenda by its whole name - wrapped, never cut with
 * "..." - and the full name is the accessible name.
 */

const css = readFileSync(resolve(__dirname, "../StrategyPrompt.module.css"), "utf8");
const block = (selector: string) =>
  new RegExp(`\\n${selector.replace(/[.[\]]/g, "\\$&")}\\s*\\{([^}]*)\\}`).exec(css)?.[1] ?? "";

const LONG_PLAYER = "Commander Aurelia Vantablack";

const players: PromptPlayer[] = [
  { discordId: "p1", color: "red", faction: "sol", displayName: LONG_PLAYER },
  { discordId: "p2", color: "blue", faction: "letnev", displayName: "Kai" },
];

function props(prompt: Partial<StrategyPrompt>): PrimaryViewProps {
  return {
    prompt: { kind: "primary", initiative: 3, step: null, draft: {}, options: {}, ...prompt },
    shell: { hue: "#888", initiative: 3, title: "Politics" },
    owner: players[1],
    players,
    table: { seating: ["red", "blue"], speaker: "blue" },
    busy: false,
    submit: () => {},
  };
}

describe("Politics full names (T-0438)", () => {
  it("speaker seats: the full player name names the seat and wraps to two lines", () => {
    render(<PoliticsPrimary {...props({ step: "choose", options: { players: ["p1"] } })} />);
    expect(screen.getByRole("button", { name: `${LONG_PLAYER} - Red` })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Kai - speaker" })).toBeDisabled();
    const seat = block(".seatName");
    expect(seat).toMatch(/-webkit-line-clamp:\s*2/);
    expect(seat).not.toMatch(/text-overflow|white-space:\s*nowrap/);
  });

  it("seat tag shows the colour display name, never the raw colour id (PT-12)", () => {
    const lgyPlayers: PromptPlayer[] = [
      { discordId: "p1", color: "LGY", faction: "sol", displayName: "Aurelia" },
      { discordId: "p2", color: "blue", faction: "letnev", displayName: "Kai" },
    ];
    render(
      <PoliticsPrimary
        {...props({ step: "choose", options: { players: ["p1"] } })}
        players={lgyPlayers}
        owner={lgyPlayers[1]}
        table={{ seating: ["LGY", "blue"], speaker: "blue" }}
      />,
    );
    expect(screen.getByRole("button", { name: "Aurelia - Light Gray" })).toBeEnabled();
    expect(screen.queryByText("LGY")).toBeNull();
    expect(screen.getByText("Light Gray")).toBeTruthy();
  });

  it("agenda and drawn action card tiles: full catalog names as accessible names, 3 lines", () => {
    const agenda = getAgenda("revolution")!.name;
    const card = getActionCard("assassin")!.name;
    render(
      <PoliticsPrimary
        {...props({ step: "agenda_order", options: { cards: ["revolution"], drawn: ["assassin"] } })}
      />,
    );
    expect(screen.getByRole("button", { name: agenda })).toHaveAttribute(
      "title",
      expect.stringContaining(agenda),
    );
    expect(screen.getByRole("button", { name: card })).toHaveTextContent(card);
    expect(screen.getByRole("button", { name: "To bottom" })).toBeEnabled();
    expect(screen.getByRole("button", { name: /Place the cards/ })).toBeEnabled();
    const name = block(".agendaName");
    expect(name).toMatch(/-webkit-line-clamp:\s*3/);
    expect(name).toMatch(/height:\s*3\.6em/);
    expect(name).toMatch(/font-size:\s*var\(--text-data\)/);
  });
});
