import { useMemo, useState } from "react";
import { IconArrowRight, IconPointer } from "@tabler/icons-react";
import {
  PAIR_SEP,
  type ActionCardInput,
  type ActionCardOption,
  type FormValue,
} from "@/api/useActionCard";
import { getPlanetData } from "@/entities/lookup/planets";
import type { MapTargetKind } from "@/state/appStore";
import { useMapTargets } from "@/domains/strategy/mapPick";
import { buttonClass } from "@/ds";
import { FieldHead, Tile } from "./DecisionTiles";
import { MapPickStatus, type MapTarget } from "./MapPickStatus";
import styles from "./DecisionFields.module.css";

type PairsInput = Extract<ActionCardInput, { kind: "pairs" }>;

/**
 * "Take X, put it in Y", one pair at a time, the way it is done at the table (RULES.md 62.17,
 * ``offer_inputs.pairs``):
 *
 * 1. click a glowing source on the map (system or planet; only unused ones glow),
 * 2. click a glowing target (legal and unused) - the pair becomes a "source → target" row,
 * 3. repeat up to ``max``; every row has × (removes the pair), a started pair is cancelled with
 *    Esc / ×.
 *
 * A source may be a STACK (``meta.count`` > 1, Transit Diodes): it stays available until it has
 * been used that many times. A field with ``distinctTargets: false`` (two ground forces onto one
 * planet) keeps a used target glowing.
 *
 * Map targets are never offered as a list (AGENTS.md): a "Click a glowing system" status line
 * with Show + the count replaces the list. Options without a map id still get a chip - a unit
 * stack inside a system is such a source (Transit Diodes). When one map spot holds SEVERAL free
 * sources (Mercer: infantry + mech on one planet), the click opens a chooser of just those unit
 * tiles instead of silently taking the first one. The field value is
 * ``"<source>><target>"`` (``PAIR_SEP``); a source without a target is a started pair, so the
 * form stays incomplete (``buildActionCardParams`` in ``useActionCard.ts``) and the window can
 * never send a source without its destination. The step order is named by the backend's
 * ``sourceLabel`` / ``targetLabel``.
 */
export function PairsField({
  input,
  value,
  disabled,
  onChange,
  mapActive = true,
  onActivateMap,
}: {
  input: PairsInput;
  value: FormValue | undefined;
  disabled: boolean;
  onChange: (value: string[]) => void;
  /** Whether this field owns the map pick (one field at a time - see ``DecisionFields``). */
  mapActive?: boolean;
  onActivateMap?: () => void;
}) {
  const entries = useMemo(() => (Array.isArray(value) ? value : []), [value]);
  const parsed = useMemo(() => entries.map(splitEntry), [entries]);
  const pairs = parsed.filter((pair) => pair.target !== null);
  const draft = parsed.find((pair) => pair.target === null)?.source ?? null;
  const uses = new Map<string, number>();
  for (const pair of pairs) uses.set(pair.source, (uses.get(pair.source) ?? 0) + 1);
  const usedTargets = new Set(pairs.map((pair) => pair.target as string));
  const sourceById = new Map(input.sources.map((option) => [option.id, option]));
  const targetById = new Map(input.targets.map((option) => [option.id, option]));
  const freeSources = input.sources.filter((option) => (uses.get(option.id) ?? 0) < capacityOf(option, input));
  const distinctTargets = input.distinctTargets !== false;
  const freeTargets = distinctTargets
    ? input.targets.filter((option) => !usedTargets.has(option.id))
    : input.targets;
  const full = pairs.length >= input.max;
  // A map spot with several free sources (infantry + mech on one planet) needs a chooser: a
  // click cannot tell the player WHICH unit was meant, and the engine never picks for them.
  const [spot, setSpot] = useState<{ target: MapTarget; options: ActionCardOption[] } | null>(
    null,
  );

  const pickSource = (id: string) => {
    if (disabled || full || !sourceById.has(id)) return;
    if (!freeSources.some((option) => option.id === id)) return;
    setSpot(null);
    onActivateMap?.();
    onChange([...entries, id]);
  };
  const pickTarget = (id: string) => {
    if (disabled || draft === null || !targetById.has(id)) return;
    if (!freeTargets.some((option) => option.id === id)) return;
    setSpot(null);
    const index = parsed.findIndex((pair) => pair.target === null);
    onChange(entries.map((entry, at) => (at === index ? `${draft}${PAIR_SEP}${id}` : entry)));
  };
  const cancelDraft = () => {
    setSpot(null);
    if (disabled || draft === null) return;
    onChange(entries.filter((entry) => splitEntry(entry).target !== null));
  };
  const removePair = (index: number) => {
    if (disabled) return;
    setSpot(null);
    onChange(entries.filter((_entry, at) => at !== index));
  };

  const stepOptions = full ? [] : draft === null ? freeSources : freeTargets;
  // Options with a map id are picked ONLY on the map (AGENTS.md); a chip is a fallback (unit
  // stacks have no map object of their own - several stacks share one system).
  const mapTargets = mapTargetsOf(stepOptions);
  const chips = stepOptions.filter((option) => mapTargetOf(option) === null);
  const matches = (option: ActionCardOption, target: string, kind: MapTargetKind) => {
    const at = mapTargetOf(option);
    return at !== null && at.kind === kind && at.id === target;
  };
  const pickOnMap = (target: string, kind: MapTargetKind) => {
    const options = (draft === null ? freeSources : freeTargets).filter((candidate) =>
      matches(candidate, target, kind),
    );
    if (options.length === 1 && options[0] !== undefined) {
      setSpot(null);
      if (draft === null) pickSource(options[0].id);
      else pickTarget(options[0].id);
      return;
    }
    if (options.length > 1) setSpot({ target: { kind, id: target }, options });
  };
  const chooseSpot = (id: string) => {
    setSpot(null);
    if (draft === null) pickSource(id);
    else pickTarget(id);
  };
  const handle = useMapTargets(
    {
      systems: mapTargets.filter((t) => t.kind === "system").map((t) => t.id),
      planets: mapTargets.filter((t) => t.kind === "planet").map((t) => t.id),
    },
    pickOnMap,
    { enabled: !disabled && mapActive },
  );

  const step =
    draft === null
      ? `Pick ${article(input.sourceLabel)} ${lower(input.sourceLabel)} to move`
      : placeStep(input.targetLabel);

  return (
    <div
      className={styles.field}
      onPointerDownCapture={handle.claim}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || (draft === null && spot === null)) return;
        event.stopPropagation();
        if (spot !== null) setSpot(null);
        if (draft !== null) cancelDraft();
      }}
    >
      <FieldHead
        label={input.label}
        hint={input.hint}
        note={`${pairs.length} / ${input.max} moved`}
        done={pairs.length > 0 && draft === null}
      />
      <div className={styles.mapStatus}>
        <span role="status">{step}</span>
        {draft !== null && (
          <button
            type="button"
            className={styles.placeRemove}
            disabled={disabled}
            aria-label={`Cancel the ${lower(input.sourceLabel)} pick`}
            title="Cancel (Esc)"
            onClick={cancelDraft}
          >
            ×
          </button>
        )}
      </div>
      {!mapActive && onActivateMap && mapTargets.length > 0 && (
        <button
          type="button"
          className={buttonClass("default", "xs")}
          aria-label={`Pick ${input.label} on the map`}
          disabled={disabled}
          onClick={onActivateMap}
        >
          <IconPointer size={13} aria-hidden="true" />
          Pick on map
        </button>
      )}
      {mapActive && mapTargets.length > 0 && (
        <MapPickStatus targets={mapTargets} handle={handle} disabled={disabled} />
      )}
      {spot !== null && spot.options.length > 0 && (
        <section
          className={styles.placePanel}
          aria-label={`Which ${lower(draft === null ? input.sourceLabel : input.targetLabel)}?`}
        >
          <h5 className={styles.placeTitle}>
            Which {lower(draft === null ? input.sourceLabel : input.targetLabel)}?
          </h5>
          <button
            type="button"
            className={styles.placeRemove}
            disabled={disabled}
            aria-label={`Cancel the ${lower(draft === null ? input.sourceLabel : input.targetLabel)} pick`}
            title="Cancel (Esc)"
            onClick={() => setSpot(null)}
          >
            ×
          </button>
          <div className={styles.tiles}>
            {spot.options.map((option) => (
              <Tile
                key={option.id}
                option={option}
                selected={false}
                disabled={disabled}
                multi={false}
                onClick={() => chooseSpot(option.id)}
              />
            ))}
          </div>
        </section>
      )}
      {chips.length > 0 && (
        <div className={styles.placeChips}>
          {chips.map((option) => {
            const left = remainingOf(option, input, uses);
            return (
              <button
                key={option.id}
                type="button"
                className={styles.placeChip}
                disabled={disabled}
                onClick={() => (draft === null ? pickSource(option.id) : pickTarget(option.id))}
              >
                {option.label}
                {Number.isFinite(left) && left > 1 && ` · ${left} left`}
              </button>
            );
          })}
        </div>
      )}
      {pairs.length > 0 && (
        <ul className={styles.placeChips} aria-label={`${input.label}: moved`}>
          {parsed.map((pair, index) =>
            pair.target === null ? null : (
              <li key={index} className={styles.placeChipWrap}>
                <span className={styles.placeChip}>
                  {valueOf(sourceById.get(pair.source))}
                  <IconArrowRight size={12} aria-hidden="true" />
                  {valueOf(targetById.get(pair.target))}
                </span>
                <button
                  type="button"
                  className={styles.placeRemove}
                  disabled={disabled}
                  aria-label={`Remove ${valueOf(sourceById.get(pair.source))} → ${valueOf(
                    targetById.get(pair.target),
                  )}`}
                  onClick={() => removePair(index)}
                >
                  ×
                </button>
              </li>
            ),
          )}
        </ul>
      )}
    </div>
  );
}

/** ``"<source>><target>"`` -> both sides; an entry without the separator is a started source. */
function splitEntry(entry: string): { source: string; target: string | null } {
  const at = entry.lastIndexOf(PAIR_SEP);
  if (at <= 0 || at >= entry.length - PAIR_SEP.length) return { source: entry, target: null };
  return { source: entry.slice(0, at), target: entry.slice(at + PAIR_SEP.length) };
}

/** How many times a source may be used: ``meta.count`` (a stack), 1 otherwise. */
function capacityOf(option: ActionCardOption, input: PairsInput): number {
  if (input.distinctSources === false) return Number.POSITIVE_INFINITY;
  const count = option.meta?.count;
  return typeof count === "number" && count > 0 ? count : 1;
}

/** Uses left on a source (``Infinity`` when it is not distinct/limited). */
function remainingOf(
  option: ActionCardOption,
  input: PairsInput,
  uses: Map<string, number>,
): number {
  return capacityOf(option, input) - (uses.get(option.id) ?? 0);
}

/** Where an option sits on the map: a planet, a system position, or nothing (chip only). */
function mapTargetOf(option: ActionCardOption): MapTarget | null {
  const meta = option.meta ?? {};
  if (typeof meta.planet === "string" && meta.planet !== "") {
    return { kind: "planet", id: meta.planet };
  }
  const id = meta.system ?? meta.position;
  if (typeof id === "string" && id !== "") return { kind: "system", id };
  return null;
}

/** Distinct map targets of a step (two units on one planet = one glowing planet). */
function mapTargetsOf(options: ActionCardOption[]): MapTarget[] {
  const seen = new Set<string>();
  const result: MapTarget[] = [];
  for (const option of options) {
    const target = mapTargetOf(option);
    if (target === null) continue;
    const key = `${target.kind}:${target.id}`;
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(target);
  }
  return result;
}

/**
 * What a row shows: a unit stack its label, a planet its display name ("Jord", not "jord"), a
 * system its position ("101"), anything else its raw value.
 */
function valueOf(option: ActionCardOption | undefined): string {
  if (!option) return "?";
  const meta = option.meta ?? {};
  if (typeof meta.baseType === "string" || typeof meta.unit === "string") return option.label;
  const target = mapTargetOf(option);
  if (target !== null) {
    if (target.kind === "planet") return getPlanetData(target.id)?.name ?? target.id;
    return target.id;
  }
  const value = option.value;
  return typeof value === "string" || typeof value === "number" ? String(value) : option.id;
}

function article(word: string): string {
  return /^[aeiou]/i.test(word) ? "an" : "a";
}

/** "Place it on your planet" reads right; a concrete target keeps "in a gravity rift". */
function placeStep(label: string): string {
  if (/^your\b/i.test(label)) return `Place it on ${lower(label)}`;
  return `Place it in ${article(label)} ${lower(label)}`;
}

function lower(text: string): string {
  return text.charAt(0).toLowerCase() + text.slice(1);
}
