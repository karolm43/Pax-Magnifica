import type { ActivityEntry } from "@/api/useBoardEditor";
import {
  prettifyId,
  resolveEffectName,
  resolveUnitName,
} from "../GameEventPanel/eventFormatting";
import { playerName, type ActivityContext } from "./describeActivity";
import { hintFor, type NamedKind } from "./Named";

/**
 * Static lookups a feed id can belong to. `Named.tsx` resolves each kind through
 * `hintFor`; the search text mirrors those names so a player can search by the name
 * they see in the log ("Gravity Drive", "Mecatol Rex", "Leadership") instead of the
 * raw id stored on the entry.
 */
const LOOKUP_KINDS: readonly NamedKind[] = [
  "actionCard",
  "agenda",
  "explore",
  "tech",
  "objective",
  "strategy",
  "planet",
  "leader",
  "promissory",
  "relic",
  "breakthrough",
  "ability",
  "legendary",
  "plot",
];

const NUMERIC = /^\d+$/;

function addSearchValue(out: string[], value: string | null | undefined, ctx: ActivityContext): void {
  if (!value) return;
  out.push(value);
  if (ctx.players[value]) out.push(playerName(ctx, value));

  const prettified = prettifyId(value);
  if (prettified && prettified !== value) out.push(prettified);

  if (NUMERIC.test(value)) {
    const card = hintFor("strategy", value, { idMap: ctx.strategyCardIdMap });
    if (card?.name) out.push(card.name);
  }
  for (const kind of LOOKUP_KINDS) {
    if (kind === "strategy") continue;
    const hint = hintFor(kind, value);
    if (hint?.name) out.push(hint.name);
  }

  const system = ctx.systemName(value);
  if (system && system !== value) out.push(system);

  if (value.includes(":")) {
    const effect = resolveEffectName(value);
    if (effect) out.push(effect);
  }
  const unit = resolveUnitName(value);
  if (unit && unit !== value) out.push(unit);
}

/**
 * Searchable plain text for one feed entry (T-0584). React nodes cannot be searched,
 * so the text is assembled from the entry's data: actor/target/turn-player names,
 * subject, detail, each fact's value/detail/planet, plus the static names those ids
 * resolve to (the same lookups `Named` uses). Lower-cased once for case-insensitive
 * matching by the Activity panel.
 */
export function activitySearchText(entry: ActivityEntry, ctx: ActivityContext): string {
  const a = entry.activity;
  const out: string[] = [];

  for (const id of [a.actor_id, a.target_id, a.turn_player]) {
    if (!id) continue;
    out.push(id, playerName(ctx, id));
  }
  addSearchValue(out, a.subject, ctx);
  addSearchValue(out, a.detail, ctx);
  addSearchValue(out, a.via, ctx);

  for (const fact of a.facts) {
    if (fact.player_id) out.push(fact.player_id, playerName(ctx, fact.player_id));
    addSearchValue(out, fact.value, ctx);
    addSearchValue(out, fact.detail, ctx);
    addSearchValue(out, fact.planet, ctx);
    addSearchValue(out, fact.via, ctx);
  }

  return out.filter(Boolean).join(" ").toLowerCase();
}
