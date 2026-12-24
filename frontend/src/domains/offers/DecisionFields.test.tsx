import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import type { ActionCardInput, FormValue } from "@/api/useActionCard";
import { act } from "react";
import { vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { DecisionFields } from "./DecisionFields";

vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => ({ discordId: "p1", faction: "sol", color: "blue", techs: ["amd"] }),
}));

/** Klik w świecący cel NA MAPIE (to, co robi warstwa mapy z ``appStore.mapPick``). */
function clickOnMap(target: string) {
  const pick = useAppStore.getState().mapPick;
  const kind = pick?.planets.includes(target) ? "planet" : "system";
  expect([...(pick?.systems ?? []), ...(pick?.planets ?? [])]).toContain(target);
  act(() => pick?.onPick(target, kind));
}

/** Formularz z prawdziwym stanem, jak w oknach decyzji. */
function Harness({ inputs }: { inputs: ActionCardInput[] }) {
  const [values, setValues] = useState<Record<string, FormValue>>({});
  return (
    <>
      <DecisionFields
        inputs={inputs}
        values={values}
        disabled={false}
        onChange={(key, next) => setValues((prev) => ({ ...prev, [key]: next }))}
      />
      <pre data-testid="values">{JSON.stringify(values)}</pre>
    </>
  );
}

const values = () => JSON.parse(screen.getByTestId("values").textContent ?? "{}") as Record<string, unknown>;

describe("DecisionFields", () => {
  it("wybór jednej opcji to kafelki, nie lista rozwijana", () => {
    render(
      <Harness
        inputs={[
          {
            key: "ship",
            kind: "choice",
            label: "Ship",
            hint: "",
            merge: false,
            options: [
              { id: "p1|cruiser", value: "p1|cruiser", label: "Cruiser I - Barony of Letnev" },
              { id: "p2|destroyer", value: "p2|destroyer", label: "Destroyer I - Federation of Sol" },
            ],
          },
        ]}
      />,
    );
    expect(screen.queryByRole("combobox")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Destroyer I/ }));
    expect(values()).toEqual({ ship: "p2|destroyer" });
    expect(screen.getByRole("button", { name: /Destroyer I/ })).toHaveAttribute("aria-pressed", "true");
  });

  it("pole liczbowe z Auto: przycisk Auto wraca do wartości podpowiedzianej przez silnik", () => {
    render(
      <Harness
        inputs={[
          { key: "carry_infantry", kind: "number", label: "Infantry to take along", hint: "", min: 0, max: 5, auto: 3 },
        ]}
      />,
    );
    expect(screen.getByText("3")).toBeTruthy(); // start = wartość Auto
    fireEvent.click(screen.getByRole("button", { name: /auto/i }));
    expect(values().carry_infantry).toBe(3);
  });

  it("wybór z listy z Auto: przycisk Auto wybiera opcję podpowiedzianą przez silnik", () => {
    render(
      <Harness
        inputs={[
          {
            key: "sleeper:wellon",
            kind: "choice",
            label: "Sleeper on Wellon",
            hint: "",
            merge: false,
            auto: "pds",
            options: [
              { id: "pds", value: "pds", label: "Replace with a Hel-Titan (PDS)" },
              { id: "keep", value: "keep", label: "Keep the sleeper token" },
            ],
          },
        ]}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Keep the sleeper/ }));
    expect(values()).toEqual({ "sleeper:wellon": "keep" });
    fireEvent.click(screen.getByRole("button", { name: /auto/i }));
    expect(values()).toEqual({ "sleeper:wellon": "pds" });
  });

  it("płatność: kafelki planet + licznik TG w jednym widżecie z paskiem", () => {
    render(
      <Harness
        inputs={[
          {
            key: "planets",
            kind: "multi",
            label: "Planets to exhaust",
            hint: "",
            min: 0,
            max: 2,
            options: [
              { id: "a", value: "a", label: "Arc Prime (4)", meta: { planet: "a", value: 4, valueKind: "resources" } },
              { id: "b", value: "b", label: "Wren Terra (2)", meta: { planet: "b", value: 2, valueKind: "resources" } },
            ],
            payment: { cost: 2, valueKind: "resources", tradeGoods: "trade_goods" },
          },
          { key: "trade_goods", kind: "number", label: "Trade goods to spend", hint: "", min: 0, max: 2 },
        ]}
      />,
    );
    expect(screen.getByText("Pay 2 resources")).toBeInTheDocument();
    // Osobnego pola liczbowego TG nie ma - jest stepper w widżecie płatności.
    expect(screen.getAllByRole("group", { name: "Trade goods" })).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "More Trade goods" }));
    fireEvent.click(screen.getByRole("button", { name: "More Trade goods" }));
    expect(values()).toEqual({ trade_goods: 2 });
    expect(screen.getByText(/Paid/)).toHaveTextContent("Paid 2 / 2");
    fireEvent.click(screen.getByRole("button", { name: /Wren Terra/ }));
    expect(values()).toEqual({ trade_goods: 2, planets: ["b"] });
    expect(screen.getByText(/Paid/)).toHaveTextContent("Paid 4 / 2 · overpaying");
  });

  it("płatność Mirror Computing: pasek i Auto liczą TG po 2", () => {
    render(
      <Harness
        inputs={[
          {
            key: "planets",
            kind: "multi",
            label: "Planets to exhaust",
            hint: "",
            min: 0,
            max: 1,
            options: [
              { id: "a", value: "a", label: "Arc Prime (1)", meta: { planet: "a", value: 1, valueKind: "resources" } },
            ],
            payment: { cost: 3, valueKind: "resources", tradeGoods: "trade_goods", tradeGoodValue: 2 },
          },
          { key: "trade_goods", kind: "number", label: "Trade goods to spend", hint: "", min: 0, max: 5 },
        ]}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "More Trade goods" }));
    expect(screen.getByText(/Paid/)).toHaveTextContent("Paid 2 / 3");
    // Auto: planeta (1) + 1 TG (x2) = 3 - dokladnie koszt, zadnego TG wiecej.
    fireEvent.click(screen.getByRole("button", { name: /Auto/ }));
    expect(values()).toEqual({ trade_goods: 1, planets: ["a"] });
    expect(screen.getByText(/Paid/)).toHaveTextContent("Paid 3 / 3");
  });

  it("technologia: wybór w drzewie technologii, nie lista", () => {
    render(
      <Harness
        inputs={[
          {
            key: "tech",
            kind: "choice",
            label: "Technology",
            hint: "",
            merge: false,
            options: [
              { id: "amd", value: "amd", label: "Antimass Deflectors" },
              { id: "gd", value: "gd", label: "Gravity Drive" },
            ],
          },
        ]}
      />,
    );
    // W formularzu nie ma listy technologii - tylko wejście do drzewa.
    expect(screen.queryByRole("button", { name: /Gravity Drive/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Choose in the technology tree" }));
    expect(screen.getAllByText("Gravity Drive").length).toBeGreaterThan(0);
  });

  it("cel: kafelek z punktami i warunkiem celu", () => {
    render(
      <Harness
        inputs={[
          {
            key: "objectives",
            kind: "multi",
            label: "Return to the deck",
            hint: "",
            min: 1,
            max: 1,
            options: [
              { id: "diversify", value: "diversify", label: "Diversify Research" },
              { id: "x", value: "x", label: "Something else" },
            ],
          },
        ]}
      />,
    );
    expect(screen.getByText("Own 2 technologies in each of 2 colors.")).toBeInTheDocument();
    expect(screen.getByText(/1 VP/)).toBeInTheDocument();
  });

  it("karta strategii z odnośnikiem: na kafelku sama nazwa, pełna karta po kliknięciu ⓘ", () => {
    render(
      <Harness
        inputs={[
          {
            key: "initiative",
            kind: "choice",
            label: "Readied or unchosen strategy card",
            hint: "",
            merge: false,
            options: [
              {
                id: "1",
                value: 1,
                label: "Leadership - initiative 1",
                meta: { ref: { kind: "strategy", id: "1" } },
              },
              {
                id: "8",
                value: 8,
                label: "Imperial - initiative 8",
                meta: { ref: { kind: "strategy", id: "8" } },
              },
            ],
          },
        ]}
      />,
    );
    // Decyzja użytkownika: bez drobnego tekstu primary/secondary na kafelku - jest pod ⓘ.
    expect(screen.queryAllByText(/^Secondary:/)).toHaveLength(0);
    expect(screen.getByText("initiative 1")).toBeInTheDocument();
    // Klik w ⓘ nie wybiera opcji, tylko otwiera pełną kartę.
    fireEvent.click(screen.getByRole("button", { name: "About Leadership" }));
    expect(values()).toEqual({});
    expect(screen.getByRole("button", { name: "About Leadership" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    fireEvent.click(screen.getByRole("button", { name: /^Imperial/ }));
    expect(values()).toEqual({ initiative: "8" });
  });

  it("Xxekir Grom: planeta na mapie, potem licznik PDS i mechów - nie lista", () => {
    const unit = (u: string, planet: string, n: number) => ({
      id: `${u}|${planet}|${n}`,
      value: `${u}|${planet}|${n}`,
      label: `${u === "pds" ? "PDS I" : "Mech"} on ${planet}`,
      meta: { unit: u, player: "p1", faction: "xxcha", color: "green", planet },
    });
    render(
      <Harness
        inputs={[
          {
            key: "units",
            kind: "multi",
            label: "PDS and mechs to place (up to 4)",
            hint: "",
            min: 1,
            max: 4,
            options: [unit("pds", "jord", 0), unit("mech", "jord", 0), unit("mech", "jord", 1), unit("mech", "mr", 0)],
          },
        ]}
      />,
    );
    // Bez wybranej planety nie ma listy jednostek ani listy planet - tylko mapa.
    expect(screen.queryByRole("group", { name: /^Mech/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Jord/ })).toBeNull();
    clickOnMap("jord");
    fireEvent.click(screen.getByRole("button", { name: "More Mech on jord" }));
    fireEvent.click(screen.getByRole("button", { name: "More Mech on jord" }));
    expect(values()).toEqual({ units: ["mech|jord|0", "mech|jord|1"] });
    // Planeta z jedną możliwością: klik w nią od razu wybiera.
    clickOnMap("mr");
    expect(values()).toEqual({ units: ["mech|jord|0", "mech|jord|1", "mech|mr|0"] });
  });

  it("Bioplasmosis: źródło i cel na mapie = +1 (bez listy planet)", () => {
    const route = (from: string, to: string) => ({
      key: `bio:${from}:${to}`,
      kind: "number" as const,
      label: `${from} to ${to}`,
      hint: "",
      min: 0,
      max: 2,
      meta: { from, to, unit: "infantry" },
    });
    render(<Harness inputs={[route("jord", "mr"), route("mr", "jord")]} />);
    clickOnMap("jord");
    clickOnMap("mr");
    clickOnMap("mr");
    expect(
      screen.getByText(
        (_, el) => el !== null && el.children.length === 0 && el.textContent === "Jord to Mecatol Rex",
      ),
    ).toBeInTheDocument();
    expect(values()).toEqual({ "bio:jord:mr": 2 });
    // Na Jord nie zostało już piechoty - kolejny klik nic nie dokłada.
    clickOnMap("mr");
    expect(values()).toEqual({ "bio:jord:mr": 2 });
  });
  it("odmowa („Do not place”) stoi osobno za „or”, wybrana mówi wprost, co się stanie (pkt 6)", () => {
    render(
      <Harness
        inputs={[
          {
            key: "pick",
            kind: "choice",
            label: "Ship",
            hint: "",
            merge: false,
            options: [
              { id: "none", value: "none", label: "Do not place" },
              { id: "p1|cruiser", value: "p1|cruiser", label: "Cruiser I - Barony of Letnev" },
            ],
          },
        ]}
      />,
    );
    expect(screen.getByText("or")).toBeTruthy();
    const decline = screen.getByRole("button", { name: /Do not place/ });
    expect(decline.hasAttribute("data-decline")).toBe(true);
    fireEvent.click(decline);
    expect(values()).toEqual({ pick: "none" });
    expect(screen.getByRole("button", { name: /Do not place/ }).textContent).toMatch(/click again to undo/);
  });

  it("wiele opcji (>18) to nadal kafelki z filtrem, nigdy lista rozwijana (U6, P2)", () => {
    const options = Array.from({ length: 24 }, (_, i) => ({
      id: `o${i}`,
      value: `o${i}`,
      label: `Option ${i}`,
    }));
    render(
      <Harness
        inputs={[{ key: "big", kind: "choice", label: "Card", hint: "", merge: false, options }]}
      />,
    );
    expect(screen.queryByRole("combobox")).toBeNull();
    fireEvent.change(screen.getByRole("searchbox", { name: /Filter Card/ }), {
      target: { value: "Option 2" },
    });
    // „Option 2”, „Option 20”…„Option 23”.
    expect(screen.getAllByRole("button", { name: /^Option 2/ })).toHaveLength(5);
    fireEvent.click(screen.getByRole("button", { name: "Option 21" }));
    expect(values()).toEqual({ big: "o21" });
  });
  it("cards the player only looks at are read-only card chips (So Ata, RULES.md 62.22)", () => {
    render(
      <Harness
        inputs={[
          {
            key: "seen",
            kind: "info",
            label: "Sol's action cards",
            hint: "Only you see these cards.",
            show: true,
            options: [
              { id: "sabotage1", value: "sabotage1", label: "Sabotage", meta: { ref: { kind: "actionCard", id: "sabotage1" } } },
              { id: "plague1", value: "plague1", label: "Plague", meta: { ref: { kind: "actionCard", id: "plague1" } } },
            ],
          },
        ]}
      />,
    );
    const list = screen.getByRole("list", { name: "Sol's action cards" });
    expect(list.querySelectorAll("[role='listitem']")).toHaveLength(2);
    const chip = screen.getByRole("button", { name: /Sabotage/ });
    expect((chip as HTMLButtonElement).disabled).toBe(true);
    expect(values()).toEqual({});
  });

  it("A-or-B decision: one block with 'or', picking a branch clears the other", () => {
    const players = (key: string, ids: string[]): ActionCardInput => ({
      key,
      kind: "choice",
      label: key === "a" ? "First branch" : "Second branch",
      hint: "",
      merge: false,
      exclusive: "g",
      options: ids.map((id) => ({ id, value: id, label: `Option ${id}` })),
    });
    render(<Harness inputs={[players("a", ["x"]), players("b", ["y"])]} />);
    expect(screen.queryByRole("button", { name: /Do not/ })).toBeNull();
    expect(screen.getByText("or")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Option x/ }));
    expect(values()).toEqual({ a: "x" });
    fireEvent.click(screen.getByRole("button", { name: /Option y/ }));
    expect(values()).toEqual({ a: null, b: "y" });
  });

  it("dependent field appears only after the controlling answer", () => {
    render(
      <Harness
        inputs={[
          {
            key: "source",
            kind: "choice",
            label: "Mech from",
            hint: "",
            merge: false,
            options: [
              { id: "none", value: null, label: "Do not place a mech" },
              { id: "reinf", value: "reinforcements", label: "Reinforcements" },
            ],
          },
          {
            key: "infantry",
            kind: "number",
            label: "Infantry to replace",
            hint: "",
            min: 0,
            max: 2,
            when: { key: "source", not_in: [null] },
          },
        ]}
      />,
    );
    expect(screen.queryByText("Infantry to replace")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Do not place a mech/ }));
    expect(screen.queryByText("Infantry to replace")).toBeNull();
    fireEvent.click(screen.getAllByRole("button", { name: /Reinforcements/ })[0]);
    expect(screen.getByText("Infantry to replace")).toBeInTheDocument();
  });

  it("count-dependent slots appear one per picked unit (Field Marshal Mercer)", () => {
    const dest = [
      { id: "x", value: "x", label: "Option x" },
      { id: "y", value: "y", label: "Option y" },
    ];
    render(
      <Harness
        inputs={[
          {
            key: "forces",
            kind: "multi",
            label: "Ground forces",
            hint: "",
            min: 0,
            max: 2,
            options: [
              { id: "a", value: "a", label: "Force A" },
              { id: "b", value: "b", label: "Force B" },
            ],
          },
          { key: "planet_1", kind: "choice", label: "Force 1 goes to", hint: "", merge: false,
            options: dest, when: { key: "forces", min_count: 1 } },
          { key: "planet_2", kind: "choice", label: "Force 2 goes to", hint: "", merge: false,
            options: dest, when: { key: "forces", min_count: 2 } },
        ]}
      />,
    );
    expect(screen.queryByText("Force 1 goes to")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Force A/ }));
    expect(screen.getByText("Force 1 goes to")).toBeInTheDocument();
    expect(screen.queryByText("Force 2 goes to")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Force B/ }));
    expect(screen.getByText("Force 2 goes to")).toBeInTheDocument();
  });
});

