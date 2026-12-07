import { HEAVY_DEATHS, type HeavyDeathClass } from "./index";

/** The layers of one heavy death (T-0173), picked by class from the registry. */
export function HeavyDeath({ kind, shipId }: { kind: HeavyDeathClass; shipId: string }) {
  const recipe = HEAVY_DEATHS[kind];
  if (!recipe) return null;
  const { Layers } = recipe;
  return (
    <span data-heavy-death={kind} aria-hidden="true" style={{ display: "contents" }}>
      <Layers shipId={shipId} />
    </span>
  );
}
