/*
 * PAX Emergency Session (T-0211): the history entry `{"emergency": true}` has no outcome,
 * so it must render as its own readable row instead of an empty result cell.
 */
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import type { Look, LookOf } from "./usePlayers";
import { AgendaHistory } from "./AgendaHistory";
import { agenda } from "./agendaOverlayHarness";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

const lookOf: LookOf = (id: string): Look => ({ name: id, rgb: "148 163 184", faction: null });

const record = () => within(screen.getByRole("complementary", { name: "Council record" }));

afterEach(() => {
  cleanup();
  setVariantData(null);
});

describe("AgendaHistory - PAX Emergency Session", () => {
  it("renders an Emergency Session entry as its own readable row", () => {
    // The PAX Emergency Session agenda is not in the (official-only) frontend mirrors;
    // in a PAX game its entry arrives with `/variant-data`, as here (T-0405).
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: {
        agendas: {
          absol_emergency1: {
            alias: "absol_emergency1",
            name: "Emergency Session",
            type: "Directive",
            target: "Agenda",
            text1: "Grants one extra agenda this phase.",
            source: "absol",
          },
        },
      },
      decks: {},
    });
    render(
      <AgendaHistory
        agenda={agenda({
          history: [{ number: 1, agenda: "absol_emergency1", emergency: true }],
        })}
        lookOf={lookOf}
      />,
    );

    expect(record().getByText("Emergency Session")).toBeTruthy();
    expect(record().getByText("Grants one extra agenda this phase.")).toBeTruthy();
    // T-0217: the quieter row type carries the PAX seal in front of the name.
    expect(record().getByRole("img", { name: "PAX component" })).toBeTruthy();
  });

  it("keeps a resolved agenda row showing its outcome", () => {
    render(
      <AgendaHistory
        agenda={agenda({
          history: [
            { number: 1, agenda: "absol_abolishment", kind: "for_against", outcome: "for" },
          ],
        })}
        lookOf={lookOf}
      />,
    );

    expect(record().getByText("For")).toBeTruthy();
    expect(record().queryByText("Grants one extra agenda this phase.")).toBeNull();
  });
});
