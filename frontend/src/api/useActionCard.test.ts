/*
 * Testy składania parametrów formularza karty akcji (RULES.md 53): format zgodny z tym,
 * czego oczekuje silnik (wartość opcji, merge słownika, listy, liczby, zakresy).
 */
import { afterEach, describe, it, expect, vi } from "vitest";
import {
  activeInputs,
  buildActionCardParams,
  exclusiveSiblings,
  hasNoLegalOption,
  postAutoPass,
  postDiscardExcess,
  postHeld,
  postPlayerUndo,
  postReactionPause,
  postRevealActionCards,
  type ActionCardInput,
} from "@/api/useActionCard";

const planet: ActionCardInput = {
  key: "planet",
  kind: "choice",
  label: "Planet",
  hint: "",
  merge: false,
  options: [
    { id: "jord", value: "jord", label: "Jord" },
    { id: "mr", value: "mr", label: "Mecatol Rex" },
  ],
};

const target: ActionCardInput = {
  key: "target",
  kind: "choice",
  label: "Ship",
  hint: "",
  merge: true,
  options: [
    {
      id: "000:p2:cruiser",
      value: { position: "000", owner: "p2", base_type: "cruiser" },
      label: "Cruiser",
    },
  ],
};

const infantry: ActionCardInput = {
  key: "planets",
  kind: "multi",
  label: "Infantry",
  hint: "",
  min: 1,
  max: 2,
  options: [
    { id: "jord#0", value: "jord", label: "Jord 1" },
    { id: "jord#1", value: "jord", label: "Jord 2" },
  ],
};

const tradeGoods: ActionCardInput = {
  key: "trade_goods",
  kind: "number",
  label: "Trade goods",
  hint: "",
  min: 0,
  max: 3,
};

describe("buildActionCardParams", () => {
  it("wybór pojedynczy zwraca wartość opcji i wymaga wyboru", () => {
    expect(buildActionCardParams([planet], {})).toEqual({ params: {}, ready: false });
    expect(buildActionCardParams([planet], { planet: "mr" })).toEqual({
      params: { planet: "mr" },
      ready: true,
    });
  });

  it("merge wkleja słownik opcji do parametrów", () => {
    const result = buildActionCardParams([target], { target: "000:p2:cruiser" });
    expect(result.ready).toBe(true);
    expect(result.params).toEqual({ position: "000", owner: "p2", base_type: "cruiser" });
  });

  it("multi zachowuje powtarzające się wartości i pilnuje zakresu", () => {
    const both = buildActionCardParams([infantry], { planets: ["jord#0", "jord#1"] });
    expect(both).toEqual({ params: { planets: ["jord", "jord"] }, ready: true });
    expect(buildActionCardParams([infantry], { planets: [] }).ready).toBe(false);
    expect(
      buildActionCardParams([infantry], { planets: ["jord#0", "jord#1", "x"] }).ready,
    ).toBe(false);
  });

  it("liczba domyślnie równa minimum i musi mieścić się w zakresie", () => {
    expect(buildActionCardParams([tradeGoods], {})).toEqual({
      params: { trade_goods: 0 },
      ready: true,
    });
    expect(buildActionCardParams([tradeGoods], { trade_goods: 5 }).ready).toBe(false);
  });

  it("formularz bez wejść jest od razu gotowy", () => {
    expect(buildActionCardParams([], {})).toEqual({ params: {}, ready: true });
  });
});

describe("buildActionCardParams - płatność", () => {
  const inputs: ActionCardInput[] = [
    {
      key: "planets",
      kind: "multi",
      label: "Planets to exhaust",
      hint: "",
      min: 0,
      max: 1,
      options: [{ id: "mr", value: "mr", label: "Mecatol Rex (1)", meta: { planet: "mr", value: 1 } }],
      payment: { cost: 2, valueKind: "resources", tradeGoods: "trade_goods" },
    },
    { key: "trade_goods", kind: "number", label: "Trade goods", hint: "", min: 0, max: 2 },
  ];

  it("nie jest gotowa, dopóki planety + TG nie pokryją kosztu", () => {
    expect(buildActionCardParams(inputs, {}).ready).toBe(false);
    expect(buildActionCardParams(inputs, { planets: ["mr"] }).ready).toBe(false);
    expect(buildActionCardParams(inputs, { planets: ["mr"], trade_goods: 1 }).ready).toBe(true);
    expect(buildActionCardParams(inputs, { trade_goods: 2 })).toEqual({
      params: { planets: [], trade_goods: 2 },
      ready: true,
    });
  });

  it("Mirror Computing: tradeGoodValue 2 liczy TG podwójnie w bramce gotowości", () => {
    const planetInput = inputs[0] as Extract<ActionCardInput, { kind: "multi" }>;
    const mirror: ActionCardInput[] = [
      { ...planetInput, payment: { cost: 3, valueKind: "resources", tradeGoods: "trade_goods", tradeGoodValue: 2 } },
      inputs[1],
    ];
    // 1 planeta (1) + 1 TG x2 = 3 calego kosztu; bez wartosci ten sam wybor nie wystarcza.
    expect(buildActionCardParams(mirror, { planets: ["mr"], trade_goods: 1 }).ready).toBe(true);
    expect(buildActionCardParams(mirror, { planets: ["mr"] }).ready).toBe(false);
    const plain: ActionCardInput[] = [
      { ...planetInput, payment: { cost: 3, valueKind: "resources", tradeGoods: "trade_goods" } },
      inputs[1],
    ];
    expect(buildActionCardParams(plain, { planets: ["mr"], trade_goods: 1 }).ready).toBe(false);
  });
});

describe("form structure: A-or-B branches and dependent fields", () => {
  const branches: ActionCardInput[] = [
    { ...planet, exclusive: "g" },
    {
      key: "player",
      kind: "choice",
      label: "Player",
      hint: "",
      merge: false,
      exclusive: "g",
      options: [{ id: "p2", value: "p2", label: "Sol" }],
    },
  ];
  const dependent: ActionCardInput[] = [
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
    { ...planet, when: { key: "source", not_in: [null] } },
  ];

  it("exactly one branch answered; the other stays out of the params", () => {
    expect(buildActionCardParams(branches, {}).ready).toBe(false);
    expect(buildActionCardParams(branches, { player: "p2" })).toEqual({
      params: { player: "p2" },
      ready: true,
    });
    expect(buildActionCardParams(branches, { planet: "jord", player: "p2" }).ready).toBe(false);
    expect(exclusiveSiblings(branches, "planet")).toEqual(["player"]);
  });

  it("a dependent field applies only when its condition holds", () => {
    expect(activeInputs(dependent, {}).map((i) => i.key)).toEqual(["source"]);
    expect(buildActionCardParams(dependent, { source: "none" })).toEqual({
      params: { source: null },
      ready: true,
    });
    expect(buildActionCardParams(dependent, { source: "reinf" }).ready).toBe(false);
    expect(buildActionCardParams(dependent, { source: "reinf", planet: "jord" }).params).toEqual({
      source: "reinforcements",
      planet: "jord",
    });
  });

  it("an untouched number counts as its default: its payment shows and must be paid (Dynamo)", () => {
    const pay = (repairs: number): ActionCardInput[] => [
      {
        key: "planets",
        kind: "multi",
        label: "Planets",
        hint: "",
        min: 0,
        max: 0,
        options: [],
        payment: { cost: 2 * repairs, valueKind: "influence", tradeGoods: "trade_goods" },
        when: { key: "repairs", in: [repairs] },
      },
      { ...tradeGoods, max: 4, when: { key: "repairs", in: [repairs] } } as ActionCardInput,
    ];
    const form: ActionCardInput[] = [
      { key: "repairs", kind: "number", label: "Repairs", hint: "", min: 1, max: 2 },
      ...pay(1),
      ...pay(2),
    ];
    expect(activeInputs(form, {}).map((i) => i.key)).toEqual(["repairs", "planets", "trade_goods"]);
    expect(buildActionCardParams(form, {}).ready).toBe(false);
    expect(buildActionCardParams(form, { trade_goods: 2 })).toEqual({
      params: { repairs: 1, planets: [], trade_goods: 2 },
      ready: true,
    });
    expect(buildActionCardParams(form, { repairs: 2, trade_goods: 2 }).ready).toBe(false);
    expect(buildActionCardParams(form, { repairs: 2, trade_goods: 4 }).ready).toBe(true);
  });

  it("count condition: planet_N applies only after N picks (Field Marshal Mercer)", () => {
    const forces: ActionCardInput = {
      key: "forces",
      kind: "multi",
      label: "Ground forces",
      hint: "",
      min: 0,
      max: 2,
      options: [
        { id: "a", value: "a", label: "Infantry" },
        { id: "b", value: "b", label: "Mech" },
      ],
    };
    const slots: ActionCardInput[] = [
      forces,
      { ...planet, key: "planet_1", when: { key: "forces", min_count: 1 } },
      { ...planet, key: "planet_2", when: { key: "forces", min_count: 2 } },
    ];
    const keys = (v: Record<string, string[]>) => activeInputs(slots, v).map((i) => i.key);
    expect(keys({})).toEqual(["forces"]);
    expect(keys({ forces: [] })).toEqual(["forces"]);
    expect(keys({ forces: ["a"] })).toEqual(["forces", "planet_1"]);
    expect(keys({ forces: ["a", "b"] })).toEqual(["forces", "planet_1", "planet_2"]);
    expect(buildActionCardParams(slots, { forces: ["a"], planet_1: "jord" })).toEqual({
      params: { forces: ["a"], planet_1: "jord" },
      ready: true,
    });
  });

  it("playability gate: one branch with options is enough, dependent fields don't block", () => {
    expect(hasNoLegalOption([branches[0], { ...planet, key: "player", exclusive: "g", options: [] }])).toBe(false);
    expect(hasNoLegalOption([dependent[0], { ...planet, options: [], when: dependent[1].when }])).toBe(false);
    expect(hasNoLegalOption([{ ...planet, options: [] }])).toBe(true);
  });
});

describe("action-card hook errors show the server text, never raw fallbacks", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  function mockFetchError(status: number, body: string) {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.resolve(new Response(body, { status, statusText: "Error" }))),
    );
  }

  it("postDiscardExcess: a 422 detail is returned verbatim for the hand dock", async () => {
    mockFetchError(422, '{"detail":"That card is not above your hand limit."}');
    await expect(postDiscardExcess("p1", "card-1")).resolves.toBe(
      "That card is not above your hand limit.",
    );
  });

  it("postDiscardExcess: a validation list becomes one sentence, not a code", async () => {
    mockFetchError(
      422,
      JSON.stringify({
        detail: [{ loc: ["body", "card_id"], msg: "Field required", type: "missing" }],
      }),
    );
    await expect(postDiscardExcess("p1", "card-1")).resolves.toBe("card_id: Field required");
  });

  it("postDiscardExcess: a non-JSON body shows a generic sentence, never the body", async () => {
    mockFetchError(500, "<html>boom secret internals</html>");
    const message = await postDiscardExcess("p1", "card-1");
    expect(message).toBe("The server hit an unexpected error - try again.");
    expect(message).not.toContain("boom");
    expect(message).not.toContain("500");
  });

  it("postRevealActionCards: a 422 detail is returned verbatim", async () => {
    mockFetchError(422, '{"detail":"Those cards are not in your hand."}');
    await expect(postRevealActionCards("p1", ["card-1"])).resolves.toBe(
      "Those cards are not in your hand.",
    );
  });

  it("postPlayerUndo: a non-JSON body shows a generic sentence, never the body", async () => {
    mockFetchError(500, "<html>boom secret internals</html>");
    const message = await postPlayerUndo("p1");
    expect(message).toBe("The server hit an unexpected error - try again.");
    expect(message).not.toContain("boom");
  });

  it("postAutoPass: a 422 detail is thrown, not a status code", async () => {
    mockFetchError(422, '{"detail":"Auto-pass is not available right now."}');
    await expect(postAutoPass("p1", true)).rejects.toThrow(
      "Auto-pass is not available right now.",
    );
  });
});

describe("window release forwards the server key (T-0485)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  function mockFetchCapture() {
    const calls: { url: string; body: Record<string, unknown> }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: { body?: string }) => {
        calls.push({ url, body: JSON.parse(init?.body ?? "{}") as Record<string, unknown> });
        return Promise.resolve(new Response("{}", { status: 200 }));
      }),
    );
    return calls;
  }

  it("postHeld release sends the key verbatim; without a key the body has none", async () => {
    const calls = mockFetchCapture();
    await postHeld("release", "p1", "p1|sabo1|1000.0");
    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toContain("/action-card/held/release");
    expect(calls[0]?.body).toEqual({ actor_id: "p1", key: "p1|sabo1|1000.0" });
    await postHeld("pass", "p1");
    expect(calls[1]?.body).toEqual({ actor_id: "p1" });
  });

  it("postReactionPause release sends the key; pass/wait send none", async () => {
    const calls = mockFetchCapture();
    await postReactionPause("release", "p2", "3|agenda.revealed|after|{}");
    expect(calls[0]?.url).toContain("/reaction-pause/release");
    expect(calls[0]?.body).toEqual({ actor_id: "p2", key: "3|agenda.revealed|after|{}" });
    await postReactionPause("pass", "p2");
    await postReactionPause("wait", "p2", null);
    expect(calls[1]?.body).toEqual({ actor_id: "p2" });
    expect(calls[2]?.body).toEqual({ actor_id: "p2" });
  });
});
