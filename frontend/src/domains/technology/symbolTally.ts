import type { ComponentRef } from "@/domains/cards/components/ComponentInfo/ComponentInfo";
import { getRelicData } from "@/entities/lookup/relics";
import { getTechData } from "@/entities/lookup/tech";
import {
  AIDA_SKIP,
  type ResearchOptions,
  type SymbolSource,
  type TechColor,
} from "./techModel";

/** What the symbols of one colour are made of, as the column head shows it. */
export type SymbolTally = {
  technologies: SymbolSource[];
  effects: SymbolSource[];
  /** Specialties of planets that can be used now: one use each. */
  planets: SymbolSource[];
  /** Specialties of exhausted planets: shown, never counted. */
  exhausted: SymbolSource[];
  /** Symbols that are always there (technologies, effects of this colour). */
  lasting: number;
  /** `lasting` plus the usable planet specialties. */
  total: number;
};

export function tallySymbols(options: ResearchOptions, color: TechColor): SymbolTally {
  const sources = options.symbolSources[color] ?? [];
  const technologies = sources.filter((s) => s.kind === "technology");
  const effects = sources.filter((s) => s.kind === "effect");
  const planets = sources.filter((s) => s.kind === "planet" && s.usable);
  const exhausted = sources.filter((s) => s.kind === "planet" && !s.usable);
  const lasting = technologies.length + effects.length;
  return { technologies, effects, planets, exhausted, lasting, total: lasting + planets.length };
}

/** A ready effect that stands for a symbol of ANY colour: shown above the tree, never inside a colour. */
type AnyColourEffect = {
  id: string;
  name: string;
  /** The game component behind it; its card is the description. */
  card: ComponentRef;
  /** What narrows it down, always in view ("unit upgrades only"). */
  limit?: string;
};

export function anyColourEffects(options: ResearchOptions): AnyColourEffect[] {
  const effects: AnyColourEffect[] = options.relicSkips.map((id) => ({
    id,
    name: getRelicData(id)?.name ?? id,
    card: { kind: "relic", id },
  }));
  for (const grant of options.grantSkips) {
    // `grant:leaders:<id>`
    const id = grant.value.split(":").pop() ?? grant.value;
    effects.push({ id: grant.value, name: grant.label, card: { kind: "leader", id } });
  }
  if (options.aida) {
    effects.push({
      id: AIDA_SKIP,
      name: getTechData(AIDA_SKIP)?.name ?? AIDA_SKIP,
      card: { kind: "tech", id: AIDA_SKIP },
      limit: "unit upgrades only",
    });
  }
  for (const paid of options.paidSkips) {
    effects.push({
      id: paid.card,
      name: paid.name,
      card: { kind: "tech", id: paid.card },
      limit: `all prerequisites, for ${paid.cost} resources`,
    });
  }
  if (options.infantrySkips.length > 0 && options.tree.some((r) => r.infantrySkip)) {
    effects.push({
      id: "infantry",
      name: "Brother Omar",
      card: { kind: "leader", id: "yincommander" },
      limit: "only technologies of other players, for 1 infantry",
    });
  }
  if (options.tree.some((r) => (r.capturedSkips?.length ?? 0) > 0)) {
    effects.push({
      id: "captured",
      name: "Riftmeld",
      card: { kind: "ability", id: "riftmeld" },
      limit: "unit upgrades only, for 1 captured unit",
    });
  }
  return effects;
}
