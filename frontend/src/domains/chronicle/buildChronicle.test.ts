import { describe, expect, it } from "vitest";
import type { Activity, ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import { buildChronicle, fill } from "./buildChronicle";
import {
  FACTION_EPITHET,
  OPENERS,
  POOLS,
  REPEAL,
  STANDINGS_LEAD,
  STANDINGS_TIE,
  type Pool,
} from "@/entities/lore/chronicleLore";

const players = {
  p1: { faction: "sol", color: "blue", display_name: "Ann", is_bot: false, faction_name: "The Federation of Sol" },
  p2: { faction: "hacan", color: "red", display_name: "Bob", is_bot: false, faction_name: "The Emirates of Hacan" },
};

let seq = 0;
function entry(partial: Partial<Activity>): ActivityEntry {
  seq += 1;
  return {
    seq,
    is_current: false,
    created_at: null,
    activity: {
      kind: "misc",
      action: "update",
      actor_id: null,
      target_id: null,
      subject: null,
      detail: null,
      round: 1,
      phase: "action",
      facts: [],
      ...partial,
    },
  };
}

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  detail: null,
  delta: null,
  ...f,
});

const names = { systemName: (pos: string) => `System ${pos}` };

describe("buildChronicle", () => {
  it("opisuje bitwę lorem i suchymi faktami", () => {
    const entries = [
      entry({
        kind: "combat",
        action: "combat.end",
        actor_id: "p1",
        target_id: "p2",
        subject: "space",
        detail: "101",
        facts: [
          fact({ type: "battle_result", player_id: "p1", detail: "winner", delta: 2 }),
          fact({ type: "units", player_id: "p2", value: "fighter", delta: -3 }),
        ],
      }),
    ];
    const [chapter] = buildChronicle({ entries, players, currentSeq: null }, names);
    const battle = chapter.entries.find((e) => e.kind === "battle");
    expect(battle?.text).toContain("System 101");
    expect(battle?.facts.join(" ")).toContain("Winner: The Federation of Sol");
    expect(battle?.facts.join(" ")).toContain("3 Fighter");
    expect(battle?.actors).toEqual(["p1", "p2"]);
  });

  it("rozróżnia podbój od kolonizacji", () => {
    const entries = [
      entry({
        facts: [
          fact({ type: "planet_gained", player_id: "p1", value: "mecatol" }),
          fact({ type: "planet_lost", player_id: "p2", value: "mecatol" }),
          fact({ type: "planet_gained", player_id: "p1", value: "lodor" }),
        ],
      }),
    ];
    const [chapter] = buildChronicle({ entries, players, currentSeq: null }, names);
    const kinds = chapter.entries.map((e) => e.kind).filter((k) => k !== "prologue");
    expect(kinds).toEqual(["conquest", "settle"]);
  });

  it("pomija cofnięte wpisy i God-Mode, a rozdziały idą po rundach ze stanem wyścigu", () => {
    const entries = [
      entry({ round: 1, facts: [fact({ type: "vp", player_id: "p1", delta: 2 }), fact({ type: "relic", player_id: "p1", value: "x" })] }),
      entry({ round: 2, facts: [fact({ type: "tech", player_id: "p2", value: "ps" })] }),
      entry({ kind: "godmode", action: "godmode.edit", round: 2, facts: [fact({ type: "tech", player_id: "p2", value: "zz" })] }),
      entry({ round: 3, facts: [fact({ type: "tech", player_id: "p2", value: "undone" })] }),
    ];
    const chapters = buildChronicle({ entries, players, currentSeq: entries[2].seq }, names);
    expect(chapters.map((c) => c.round)).toEqual([1, 2]);
    expect(chapters[0].standings[0]).toEqual({ playerId: "p1", vp: 2 });
    expect(chapters[0].closing).toContain("2 points");
    expect(chapters[1].entries.filter((e) => e.kind === "tech")).toHaveLength(1);
    expect(chapters[1].entries[0].minor).toBe(true);
  });

  it("jest deterministyczna: ten sam feed daje ten sam tekst", () => {
    const entries = [entry({ facts: [fact({ type: "relic", player_id: "p1", value: "r" })] })];
    const a = buildChronicle({ entries, players, currentSeq: null }, names);
    const b = buildChronicle({ entries, players, currentSeq: null }, names);
    expect(a).toEqual(b);
    expect(a[0].entries.some((e) => e.kind === "relic")).toBe(true);
  });

  it("zdanie otwierające rundę nawiązuje do poprzedniej i ma innego kronikarza", () => {
    const entries = [
      entry({
        round: 1,
        kind: "combat",
        action: "combat.end",
        actor_id: "p1",
        target_id: "p2",
        subject: "space",
        detail: "101",
        facts: [fact({ type: "battle_result", player_id: "p1", detail: "winner", delta: 2 })],
      }),
      entry({ round: 2, facts: [fact({ type: "relic", player_id: "p2", value: "x" })] }),
      entry({ round: 3, facts: [fact({ type: "tech", player_id: "p1", value: "ps" })] }),
    ];
    const [r1, r2, r3] = buildChronicle({ entries, players, currentSeq: null }, names);
    expect(r1.opener.text).toMatch(/throne|Emperor/);
    expect(r2.opener.text).toMatch(/System 101|Federation|Hacan|battle/);
    expect(r3.opener.text).toContain("The Emirates of Hacan");
    expect(new Set([r1, r2, r3].map((c) => c.opener.author)).size).toBe(3);
  });
});

const ALL_POOLS: { name: string; pool: Pool }[] = [
  ...Object.entries(POOLS).map(([name, pool]) => ({ name: `POOLS.${name}`, pool })),
  ...Object.entries(OPENERS).map(([name, pool]) => ({ name: `OPENERS.${name}`, pool })),
  { name: "REPEAL", pool: REPEAL },
  { name: "STANDINGS_LEAD", pool: STANDINGS_LEAD },
  { name: "STANDINGS_TIE", pool: STANDINGS_TIE },
];

const epithetTemplates = ALL_POOLS.flatMap(({ name, pool }) =>
  pool
    .filter((t) => /\{Ae\}|\{Be\}/.test(t))
    .map((template) => ({ name, template })),
);

const VARS: Record<string, string> = {
  A: "Alpha",
  B: "Beta",
  planet: "Jord",
  system: "System",
  place: "Place",
  obj: "Objective",
  law: "Law",
  tech: "Tech",
  relic: "Relic",
  leader: "Leader",
  card: "Card",
  detail: "Detail",
  lead: "Lead",
  n: "1",
  vp: "1",
  round: "1",
  ordinal: "first",
};

/** Naive substitution + sentence capitalisation (the pre-fix behaviour), as oracle for bare names. */
function naiveFill(template: string, vars: Record<string, string>): string {
  const text = template.replace(/\{(\w+)\}/g, (_, key: string) => vars[key] ?? "");
  return text.replace(/(^|[.!?]\s+)([a-z])/g, (_, lead: string, c: string) => lead + c.toUpperCase());
}

describe("epithet closing comma (T-0560)", () => {
  const epithet = FACTION_EPITHET.arborec; // "the Arborec, children of the Symphony"

  it("(a) every epithet template closes the appositive before a following word", () => {
    expect(epithet).toBe("the Arborec, children of the Symphony");
    const failures: string[] = [];
    for (const { name, template } of epithetTemplates) {
      const filled = fill([template], "seed", { ...VARS, Ae: epithet, Be: epithet });
      for (const m of filled.matchAll(/children of the Symphony/g)) {
        const next = filled[m.index + m[0].length];
        if (next !== undefined && !",.!?;:".includes(next)) {
          failures.push(`${name}: ${template} => ${filled}`);
        }
      }
    }
    expect(
      failures,
      `${failures.length} epithet template(s) without a closing comma:\n${failures.join("\n")}`,
    ).toEqual([]);
    // Sanity: the corpus really contains epithet templates to check.
    expect(epithetTemplates.length).toBeGreaterThan(0);
  });

  it("(b) bare names never gain a stray comma", () => {
    const failures: string[] = [];
    for (const { name, template } of epithetTemplates) {
      const vars = { ...VARS, Ae: "Sol", Be: "Sol" };
      const filled = fill([template], "seed", vars);
      if (filled !== naiveFill(template, vars)) {
        failures.push(`${name}: ${template} => ${filled} (expected ${naiveFill(template, vars)})`);
      }
      // The naive-equality check above is exactly (b): a "Sol, " + lowercase word
      // the template did not have would make filled differ from the naive oracle.
    }
    expect(failures, failures.join("\n")).toEqual([]);
  });

  it("(c) no template uses {Ae}'s / {Be}'s", () => {
    const offenders = ALL_POOLS.flatMap(({ name, pool }) =>
      pool.filter((t) => /\{(Ae|Be)\}'s/.test(t)).map((t) => `${name}: ${t}`),
    );
    expect(offenders).toEqual([]);
  });

  it("fill() appends the comma only before whitespace + word/digit/placeholder", () => {
    const e = epithet;
    expect(fill(["{Ae} took Jord"], "s", { Ae: e })).toBe("The Arborec, children of the Symphony, took Jord");
    expect(fill(["{Ae} 2 took"], "s", { Ae: e })).toBe("The Arborec, children of the Symphony, 2 took");
    expect(fill(["{Ae} {planet} fell"], "s", { Ae: e, planet: "Jord" })).toBe(
      "The Arborec, children of the Symphony, Jord fell",
    );
    expect(fill(["{Ae}."], "s", { Ae: e })).toBe("The Arborec, children of the Symphony.");
    expect(fill(["{Ae}: Jord"], "s", { Ae: e })).toBe("The Arborec, children of the Symphony: Jord");
    expect(fill(["{Ae}'s flag"], "s", { Ae: e })).toBe("The Arborec, children of the Symphony's flag");
    expect(fill(['{Ae} "Jord"'], "s", { Ae: e })).toBe('The Arborec, children of the Symphony "Jord"');
    expect(fill(["{Ae}"], "s", { Ae: e })).toBe("The Arborec, children of the Symphony");
    expect(fill(["{Ae} took Jord"], "s", { Ae: "Sol" })).toBe("Sol took Jord");
    expect(fill(["{Be} took Jord"], "s", { Be: e })).toBe("The Arborec, children of the Symphony, took Jord");
  });
});

