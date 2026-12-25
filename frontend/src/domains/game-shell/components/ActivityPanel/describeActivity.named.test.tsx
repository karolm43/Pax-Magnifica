import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity, ActivityFact, ActivityFactType } from "@/api/useBoardEditor";
import { ACTIVITY_ACTIONS, ACTIVITY_FACT_TYPES, type ActivityAction } from "@/entities/data/activity.gen";
import { getAbility } from "@/entities/lookup/abilities";
import { getLeaderById } from "@/entities/lookup/leaders";
import { activitySearchText } from "./activitySearchText";
import { describeActivity, type ActivityContext } from "./describeActivity";

/*
 * T-0907: every component the feed names explains itself on hover. Each fact type and action of the
 * generated vocabulary has either samples with the names that must carry a description, or the reason
 * why it names no component. Both records are exhaustive, so a new entry has to be added here.
 */

const ctx: ActivityContext = {
  players: {
    p1: { faction: "yssaril", color: "green", display_name: "Kyver", is_bot: false },
    p2: { faction: "saar", color: "red", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "Lodor 3/1",
};

type FactSample = [fact: Partial<ActivityFact>, ...names: string[]];
type ActionSample = [entry: Partial<Activity>, ...names: string[]];

const LEADERSHIP = "1";
const CRUISER = { value: "cruiser", delta: 1 };
const NUMBERS = "numbers only";
const PLACES = "names only systems, a token or a phase";
const BOARD_ONLY = "board effect, no feed line";

const FACTS: Record<ActivityFactType, FactSample[] | string> = {
  vp: NUMBERS,
  tg: NUMBERS,
  commodities: NUMBERS,
  cc: NUMBERS,
  hand: "a hidden hand: the count only, never a card",
  debt: NUMBERS,
  promise: "the players' own words",
  tech: [[{ value: "gd" }, "Gravity Drive"]],
  tech_lost: [[{ value: "gd" }, "Gravity Drive"]],
  tech_exhausted: [[{ value: "gd" }, "Gravity Drive"]],
  tech_readied: [[{ value: "gd" }, "Gravity Drive"]],
  repaired: [[{ ...CRUISER, detail: "space", position: "101" }, "Cruiser"]],
  planet_gained: [[{ value: "lodor" }, "Lodor"]],
  planet_lost: [[{ value: "lodor" }, "Lodor"]],
  planet_exhausted: [[{ value: "lodor" }, "Lodor"]],
  planet_destroyed: [[{ value: "lodor" }, "Lodor"]],
  action_card: [[{ value: "sabo1" }, "Sabotage"]],
  action_card_discarded: [[{ value: "sabo1" }, "Sabotage"]],
  action_card_taken: [[{ value: "sabo1" }, "Sabotage"]],
  action_card_revealed: [[{ value: "sabo1" }, "Sabotage"]],
  queued_played: [
    [{ value: "sabo1", detail: "action_card" }, "Sabotage"],
    [{ value: "blue_sftt", detail: "promissory" }, "Support for the Throne"],
    [{ value: "ability:stall_tactics", detail: "component" }, "Stall Tactics"],
    [{ value: "leader:saaragent", detail: "component", via: "yssarilagent" }, "Ssruu (as Captain Mendosa)"],
  ],
  agenda: [[{ value: "mutiny" }, "Mutiny"]],
  agenda_placement: "the cards stay face down",
  executive_agenda: [[{ value: "mutiny" }, "Mutiny", "Executive Order"]],
  explore_card: [[{ value: "aw1" }, "Abandoned Warehouses"]],
  card_revealed: [[{ value: "aw1", detail: "drawn", planet: "lodor" }, "Abandoned Warehouses", "Lodor"]],
  card_reveal_source: [
    [{ value: "action_card:sabo1" }, "Sabotage"],
    [{ value: "leaders:saaragent" }, "Captain Mendosa"],
    [{ value: "leaders:saaragent", via: "yssarilagent" }, "Ssruu (as Captain Mendosa)"],
  ],
  relic_fragment: [[{ value: "crf1" }, "Cultural Relic Fragment"]],
  frontier_card: [[{ value: "ed1" }, "Enigmatic Device"]],
  promissory_in_play: [[{ value: "blue_sftt" }, "Support for the Throne"]],
  promissory_traded: [[{ value: "blue_sftt" }, "Support for the Throne"]],
  objective_revealed: [[{ value: "corner" }, "Corner the Market"]],
  objective_scored: [[{ value: "corner" }, "Corner the Market"]],
  secret_scored: [[{ value: "btv" }, "Brave the Void"]],
  units: [[CRUISER, "Cruiser"]],
  moved: [[{ ...CRUISER, detail: "101" }, "Cruiser"]],
  landed: [[{ value: "infantry", delta: 1, detail: "lodor" }, "Infantry", "Lodor"]],
  carried: [[{ value: "infantry", delta: 1 }, "Infantry"]],
  rift_lost: [[{ ...CRUISER, detail: "101" }, "Cruiser"]],
  galvanized: [[{ ...CRUISER, position: "101" }, "Cruiser"]],
  setup_placement: [[{ value: "lodor", units: { infantry: 1 } }, "infantry", "Lodor"]],
  gravity_drive: [
    [{ value: "cruiser" }, "Gravity Drive", "Cruiser"],
    [{ value: "cruiser", detail: "relics:dominusorb" }, "Dominus Orb", "Cruiser"],
  ],
  move_route: PLACES,
  system_token: PLACES,
  supernova: PLACES,
  tile_replaced: PLACES,
  icon_rally: PLACES,
  crimson_swap: PLACES,
  breach_placed: PLACES,
  breach_flipped: PLACES,
  breach_removed: PLACES,
  unit_wormhole: PLACES,
  unit_wormhole_removed: PLACES,
  frontier_tokens: PLACES,
  fracture_entered: PLACES,
  phase_started: PLACES,
  tactical_finished: PLACES,
  battle_result: PLACES,
  battle_retreat: PLACES,
  custodians_removed: PLACES,
  custodians_returned: PLACES,
  custodians_placed: PLACES,
  deck_reshuffled: "names a deck, not a card",
  reactions_passed: "names players and the pause",
  speaker: "names a player",
  winner: "names a player",
  eliminated: "names a player",
  faction_flipped: "names two factions",
  plot_placed: "a facedown plot: its number only",
  plot_token: "a facedown plot: its number only",
  plot_revealed: [[{ value: "seethe", delta: 1 }, "Seethe"]],
  plot_secret: [[{ value: "btv", detail: "p2" }, "Brave the Void", "Plots Within Plots"]],
  relic: ["gained", "lost", "placed", "purged", "exhausted", "ready"].map(
    (detail): FactSample => [{ value: "shard", detail }, "Shard of the Throne"],
  ),
  leader: [[{ value: "saaragent", detail: "exhausted" }, "Captain Mendosa"]],
  leader_tg: [[{ value: "nomadagentartuno", delta: 1 }, "Artuno the Betrayer"]],
  breakthrough_unlocked: [[{ value: "yssarilbt" }, "Deepgloom Executable"]],
  strategy_card_gained: [[{ value: LEADERSHIP }, "Leadership"]],
  strategy_card_returned: [[{ value: LEADERSHIP }, "Leadership"]],
  strategy_card_exhausted: [[{ value: LEADERSHIP }, "Leadership"]],
  strategy_card_readied: [[{ value: LEADERSHIP }, "Leadership"]],
  secondary_skipped: [[{ value: LEADERSHIP }, "Leadership"]],
  overrule_performed: [[{ value: LEADERSHIP, detail: "primary" }, "Leadership"]],
  law_enacted: [[{ value: "mutiny", detail: "lodor" }, "Mutiny", "Lodor"]],
  law_repealed: [[{ value: "mutiny" }, "Mutiny"]],
  laws_blanked: [[{ value: "action_cards:sabo1" }, "Sabotage"]],
  rider: [[{ value: "sabo1", detail: "lodor" }, "Sabotage", "Lodor"]],
  rider_settled: [[{ value: "sabo1", detail: "mutiny", delta: 1 }, "Sabotage", "Mutiny"]],
  role_declared: [[{ detail: "lodor" }, "Lodor"]],
  votes_moved: [[{ value: "lodor", detail: LEADERSHIP, delta: 3 }, "Lodor", "Leadership"]],
  legendary_ability: [
    // The ability names come with `/variant-data` (describeActivity.legendaries.test.tsx).
    [{ value: "silence", detail: "cruiser", position: "101" }, "cruiser"],
    [{ value: "tarrock", detail: "lodor" }, "Lodor"],
  ],
  tarrock_result: [[{ value: "tarrock", detail: "lodor", delta: 1 }, "Lodor"]],
  attached: [[{ value: "saarhero", detail: "lodor" }, "Gurno Aggero", "Lodor"]],
  effect: [
    [{ value: "leaders:letnevhero", detail: "turn" }, "Darktalon Treilla"],
    [{ value: "leaders:letnevagent:die", detail: "combat_round" }, "Viscount Unlenn"],
    [{ value: "relics:shard", detail: "turn" }, "Shard of the Throne"],
    [{ value: "planets:lodor", detail: "turn" }, "Lodor"],
    [{ value: "leaders:saaragent", detail: "turn", via: "yssarilagent" }, "Ssruu (as Captain Mendosa)"],
  ],
  ability_used: [
    [{ value: "leaders:saaragent", detail: "move value 3" }, "Captain Mendosa"],
    [{ value: "leaders:saaragent", detail: "move value 3", via: "yssarilagent" }, "Ssruu (as Captain Mendosa)"],
    [{ value: "leaders:yssarilcommander" }, "So Ata"],
    [{ value: "abilities:stall_tactics" }, "Stall Tactics"],
    [{ value: "breakthroughs:yssarilbt" }, "Deepgloom Executable"],
    [{ value: "technologies:mi" }, "Mageon Implants"],
    [{ value: "relics:shard" }, "Shard of the Throne"],
    [{ value: "agendas:mutiny" }, "Mutiny"],
    [{ value: "action_cards:sabo1" }, "Sabotage"],
    [{ value: "promissory_notes:blue_sftt" }, "Support for the Throne"],
    [{ value: "units:deepwrought_mech" }, "Eanautic"],
  ],
  offer_lapsed: [[{ value: "leaders:saaragent" }, "Captain Mendosa"]],
  commodities_as_tg: [[{ value: "leaders:keleresagent" }, getLeaderById("keleresagent")!.name]],
  ocean_card: [[{ value: "ocean1", detail: "gained" }, "Coral Reef"]],
  coexisting: [[{ value: "lodor" }, "Lodor"]],
  eanautic_dive: [[{ value: "101", detail: "102" }, "Eanautic"]],
  faction_token: [
    [{ value: "voidtether", detail: "border:102", position: "101" }, "Void Tether"],
    [{ value: "sleeper", detail: "lodor" }, "Lodor"],
  ],
  faction_token_removed: [[{ value: "voidtether", detail: "border:102", position: "101" }, "Void Tether"]],
  destruction_prevented: [[{ value: "lodor", delta: 1 }, "Lodor"]],
  sundered: [[{ position: "101", delta: 2 }, getAbility("sundered")!.name]],
  skimmed: [[{ value: "sabo1", detail: "p2" }, "Sabotage", "Data Skimmer"]],
  survival_instinct: [[{ value: "101", detail: "102", delta: 1 }, getAbility("survivalinstinct")!.name]],
  structures_landed: [[{ value: "lodor", delta: 1 }, "Lodor"]],
  last_dispatch: [[{ value: "cruiser", position: "101" }, "Last Dispatch", "Cruiser"]],
  area: BOARD_ONLY,
  hero_planet: BOARD_ONLY,
  hero_ship: BOARD_ONLY,
  cannon_shot: BOARD_ONLY,
  obsidian_fx: BOARD_ONLY,
};

const PLAYERS = "names only players or the table";

const ACTIONS: Record<ActivityAction, ActionSample[] | string> = {
  "game.start": PLAYERS,
  "turn.undo": PLAYERS,
  "turn.end": PLAYERS,
  "turn.pass": PLAYERS,
  "turn.next": PLAYERS,
  "phase.start": PLAYERS,
  "round.start": PLAYERS,
  "speaker.set": PLAYERS,
  "reactions.wait": PLAYERS,
  "reactions.window": PLAYERS,
  "reactions.quick": PLAYERS,
  "reactions.passed": PLAYERS,
  seat_covered_by_bot: PLAYERS,
  seat_returned: PLAYERS,
  "setup.faction": PLAYERS,
  "setup.home": PLAYERS,
  "boost.request": [[{ subject: "saaragent" }, "Captain Mendosa"]],
  "strategy.pick": [[{ subject: LEADERSHIP }, "Leadership"]],
  "strategy.play": [[{ subject: LEADERSHIP }, "Leadership"]],
  "strategy.secondary": ["exec", "pass", "cannot_pay:no_strategy_token"].map(
    (detail): ActionSample => [{ subject: LEADERSHIP, detail }, "Leadership"],
  ),
  "tactical.activate": PLACES,
  "tactical.move": PLACES,
  "tactical.produce": PLACES,
  "tactical.end": PLACES,
  "tactical.capture": [[{ subject: "lodor" }, "Lodor"]],
  "tactical.component": [
    [{ subject: "sabo1", detail: "action_card" }, "Sabotage"],
    [{ subject: "gd", detail: "technology" }, "Gravity Drive"],
    [{ subject: "shard", detail: "relic" }, "Shard of the Throne"],
    [{ subject: "shard" }, "Shard of the Throne"],
    [{ subject: "planet:lodor" }, "Lodor"],
    [{ subject: "titanprototype", detail: "relic", via: "yssarilagent" }, "Ssruu (as JR-XS455-O)"],
  ],
  "component.use": [
    [{ subject: "saaragent", detail: "leader" }, "Captain Mendosa"],
    [{ subject: "saaragent", detail: "leader", via: "yssarilagent" }, "Ssruu (as Captain Mendosa)"],
    [{ subject: "titanprototype", detail: "relic", via: "yssarilagent" }, "Ssruu (as JR-XS455-O)"],
    [{ subject: "letnevhero", detail: "leader" }, "Darktalon Treilla"],
    [{ subject: "stall_tactics", detail: "ability" }, "Stall Tactics"],
    [{ subject: "yssarilbt", detail: "breakthrough" }, "Deepgloom Executable"],
    [{ subject: "mi", detail: "technology" }, "Mageon Implants"],
    [{ subject: "deepwrought_mech", detail: "unit" }, "Eanautic"],
  ],
  "promissory.play": [[{ subject: "blue_sftt" }, "Support for the Throne"]],
  "tech.exhaust": [[{ subject: "gd" }, "Gravity Drive"]],
  "tech.research": [[{ subject: "gd" }, "Gravity Drive"]],
  "tech.gained": [[{ subject: "gd" }, "Gravity Drive"]],
  "tech.ability": [[{ subject: "gd" }, "Gravity Drive"]],
  "leader.state": [[{ subject: "saaragent", detail: "exhausted" }, "Captain Mendosa"]],
  "combat.start": [[{ subject: "lodor" }, "Lodor"]],
  "combat.losses": [[{ subject: "lodor" }, "Lodor"]],
  "combat.end": [[{ subject: "lodor" }, "Lodor"]],
  "combat.retreat_announce": PLAYERS,
  "combat.retreat": PLACES,
  "invasion.begin": PLACES,
  "invasion.establish": PLACES,
  "invasion.bombard": [[{ subject: "lodor" }, "Lodor"]],
  "invasion.defense": [[{ subject: "lodor" }, "Lodor"]],
  "invasion.declare": [[{ subject: "lodor" }, "Lodor"]],
  "invasion.commit": "its landed facts name the planet and the units",
  "spacecannon.fire": PLAYERS,
  "spacecannon.losses": PLACES,
  transaction: PLAYERS,
  "transaction.opened": PLAYERS,
  "transaction.agreed": PLAYERS,
  "transaction.closed": PLAYERS,
  "debt.give": PLAYERS,
  "debt.return": PLAYERS,
  "promise.give": PLAYERS,
  "promise.kept": PLAYERS,
  "promise.broken": PLAYERS,
  "promise.reveal": PLAYERS,
  "promise.settle": PLAYERS,
  "proposal.create": PLAYERS,
  "proposal.change": PLAYERS,
  "proposal.agree": PLAYERS,
  "proposal.decline": PLAYERS,
  "capture.return_own": "the engine sends a finished phrase (count and unit), no id",
  "station.convert": [[{ subject: "lodor" }, "Lodor"]],
  "objective.score": [[{ subject: "corner" }, "Corner the Market"]],
  "agenda.reveal": [[{ subject: "mutiny" }, "Mutiny"]],
  "objective.reveal": [[{ subject: "corner" }, "Corner the Market"]],
  "agenda.vote": [
    [{ subject: "lodor", detail: "3" }, "Lodor"],
    [{ subject: LEADERSHIP, detail: "3" }, "Leadership"],
    [{ subject: "mutiny", detail: "3" }, "Mutiny"],
    [{ subject: "corner", detail: "3" }, "Corner the Market"],
  ],
  "agenda.decide": [[{ subject: "lodor" }, "Lodor"]],
  "agenda.abstain": PLAYERS,
  "agenda.cannot_vote": PLAYERS,
  "agenda.discard": PLAYERS,
  "agenda.rider": PLAYERS,
  "agenda.next": PLAYERS,
  "scoring.finish": PLAYERS,
  "scoring.redistribute": PLAYERS,
  "explore.draw": [[{ subject: "aw1", detail: "lodor" }, "Abandoned Warehouses", "Lodor"]],
  "explore.resolve": [[{ subject: "aw1" }, "Abandoned Warehouses"]],
  "godmode.edit": PLAYERS,
  update: "headed by one of its facts, which are checked above",
};

function fact(type: ActivityFactType, fields: Partial<ActivityFact>): ActivityFact {
  return { type, player_id: "p1", value: null, delta: null, detail: null, ...fields };
}

function entry(action: ActivityAction, fields: Partial<Activity>): Activity {
  return {
    kind: "misc", action, actor_id: "p1", target_id: "p2", subject: null, detail: null,
    round: 1, phase: "action", facts: [], ...fields,
  };
}

/** Names that carry a description: `Named` makes them focusable only when it has a hint. */
function explained(root: Element): string[] {
  return [...root.querySelectorAll('[tabindex="0"]')].map((node) => node.textContent ?? "");
}

const PLAIN_BOLD_OK = new Set(["Kyver", "Jace", "3"]);

function expectExplained(root: Element, names: string[], what: string): void {
  const found = explained(root);
  for (const wanted of names) {
    expect(found.some((text) => text.toLowerCase().includes(wanted.toLowerCase())), `${what}: "${wanted}" has no description`).toBe(true);
  }
  for (const bold of root.querySelectorAll("b")) {
    const plain = !bold.closest('[tabindex="0"]') && !bold.querySelector('[tabindex="0"]');
    if (plain) {
      expect(PLAIN_BOLD_OK.has(bold.textContent ?? ""), `${what}: "${bold.textContent}" is plain bold`).toBe(true);
    }
  }
}

describe("describeActivity - every named component has a description (T-0907)", () => {
  it("the samples cover the whole generated vocabulary", () => {
    expect(Object.keys(FACTS).sort()).toEqual([...ACTIVITY_FACT_TYPES].sort());
    expect(Object.keys(ACTIONS).sort()).toEqual([...ACTIVITY_ACTIONS].sort());
  });

  const facts = Object.entries(FACTS).flatMap(([type, samples]) =>
    typeof samples === "string" ? [] : samples.map((s) => [type as ActivityFactType, s] as const),
  );
  it.each(facts)("fact %s: %j", (type, [fields, ...names]) => {
    const view = describeActivity(entry("turn.end", { facts: [fact(type, fields)] }), ctx);
    expect(view.facts, `${type} has a line`).toHaveLength(1);
    const line = render(<div>{view.facts[0].text}</div>);
    expectExplained(line.container, names, type);
    cleanup();
    // The same fact heading an unlabelled entry (T-0404).
    const headed = describeActivity(entry("update", { facts: [fact(type, fields)] }), ctx);
    expectExplained(render(<div>{headed.headline}</div>).container, names, `${type} headline`);
  });

  const actions = Object.entries(ACTIONS).flatMap(([action, samples]) =>
    typeof samples === "string" ? [] : samples.map((s) => [action as ActivityAction, s] as const),
  );
  it.each(actions)("action %s: %j", (action, [fields, ...names]) => {
    const view = describeActivity(entry(action, fields), ctx);
    expectExplained(render(<div>{view.headline}</div>).container, names, action);
  });
});

describe("describeActivity - Ssruu as another agent (T-0907)", () => {
  const used = fact("ability_used", { value: "leaders:saaragent", detail: "move value 3", via: "yssarilagent" });
  const spent = fact("leader", { value: "yssarilagent", detail: "exhausted" });

  it("the headline and the fact line say so, the use before the exhaustion", () => {
    const view = describeActivity(entry("update", { facts: [spent, used] }), ctx);
    const { container } = render(<div>{view.headline}</div>);
    expect(container).toHaveTextContent("Kyver used Ssruu (as Captain Mendosa): move value 3");
    cleanup();
    expect(render(<div>{view.facts[1].text}</div>).container).toHaveTextContent(
      "used Ssruu (as Captain Mendosa): move value 3",
    );
  });

  it("the units an ability placed are explained too", () => {
    const placed = fact("ability_used", { value: "abilities:stall_tactics", units: { mech: 2, cruiser: 1 } });
    const view = describeActivity(entry("turn.end", { facts: [placed] }), ctx);
    const { container } = render(<div>{view.facts[0].text}</div>);
    expect(container).toHaveTextContent("used Stall Tactics (2 Mechs, 1 Cruiser)");
    expectExplained(container, ["Mech", "Cruiser"], "placed units");
  });

  it("the exhausted leader is headed by its own use, not by the first one", () => {
    const other = fact("ability_used", { player_id: "p2", value: "leaders:letnevagent", detail: "1 more die" });
    const headline = (facts: ActivityFact[]) =>
      render(<div>{describeActivity(entry("update", { facts }), ctx).headline}</div>).container;
    expect(headline([spent, other, used])).toHaveTextContent("Kyver used Ssruu (as Captain Mendosa)");
    cleanup();
    const own = fact("leader", { player_id: "p2", value: "letnevagent", detail: "exhausted" });
    expect(headline([own, used, other])).toHaveTextContent("Jace used Viscount Unlenn");
  });

  it("shows both descriptions", async () => {
    const view = describeActivity(entry("component.use", { subject: "saaragent", detail: "leader", via: "yssarilagent" }), ctx);
    const { container } = render(<div>{view.headline}</div>);
    fireEvent.focus(container.querySelector('[tabindex="0"]')!);
    expect(await screen.findByText(getLeaderById("yssarilagent")!.abilityText)).toBeInTheDocument();
    expect(screen.getByText(getLeaderById("saaragent")!.abilityText)).toBeInTheDocument();
  });

  it("a deal is headed by the owner who used the agent, not by the player it helps", () => {
    const view = describeActivity(entry("update", {
      facts: [
        fact("leader", { player_id: "p2", value: "saaragent", detail: "exhausted" }),
        fact("effect", { value: "leaders:saaragent", detail: "tactical_action" }),
        fact("ability_used", { player_id: "p2", value: "leaders:saaragent", detail: "move value 3" }),
      ],
    }), ctx);
    const { container } = render(<div>{view.headline}</div>);
    expect(container).toHaveTextContent("Jace used Captain Mendosa: move value 3");
    expect(container).not.toHaveTextContent("Ssruu");
  });

  it("an old entry without `via` and an unknown id stay readable", () => {
    const view = describeActivity(entry("component.use", { subject: "gone", detail: null }), ctx);
    expect(render(<div>{view.headline}</div>).container).toHaveTextContent("Kyver used a component");
    cleanup();
    const old = describeActivity(entry("component.use", { subject: "saaragent", detail: "leader" }), ctx);
    expect(render(<div>{old.headline}</div>).container).toHaveTextContent("Kyver used Captain Mendosa");
  });

  it("the log search finds the entry by both plain names", () => {
    const text = activitySearchText(
      { seq: 1, is_current: true, created_at: null, activity: entry("update", { facts: [used] }) },
      ctx,
    );
    expect(text).toContain("ssruu");
    expect(text).toContain("captain mendosa");
  });
});
