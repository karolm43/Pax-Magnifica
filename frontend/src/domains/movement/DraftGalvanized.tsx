import { useAppStore } from "@/state/appStore";
import { GalvanizedIcon } from "@/shared/ui/GalvanizedIcon/GalvanizedIcon";
import { Stepper } from "@/shared/ui/Stepper/Stepper";
import { asyncOfBase, pickGalvanized, pickKey } from "./routeTypes";

/**
 * Which of the identical units in the edited leg are galvanized (RULES.md 62.27): one −/+ row per
 * picked stack, shown only when there is a real choice. Used by the picker on the map and by the
 * leg editor (both edit the same draft).
 */
export function DraftGalvanized({ unitName }: { unitName: (asyncId: string) => string }) {
  const draft = useAppStore((s) => s.moveDraft);
  const setDraftGalvanized = useAppStore((s) => s.setDraftGalvanized);
  if (!draft?.route) return null;
  const route = draft.route;
  const rows = Object.values(draft.picks).flatMap((pick) => {
    const choice = pickGalvanized(route, pick);
    return choice.min < choice.max ? [{ pick, choice }] : [];
  });
  if (rows.length === 0) return null;
  return (
    <div role="group" aria-label="Galvanized units that move">
      {rows.map(({ pick, choice }) => (
        <Stepper
          key={pickKey(pick)}
          icon={<GalvanizedIcon />}
          label={`Galvanized ${unitName(asyncOfBase(pick.baseType))}`}
          hint={`of the ${pick.count} moving`}
          value={choice.value}
          min={choice.min}
          max={choice.max}
          onChange={(next) => setDraftGalvanized(pickKey(pick), next)}
        />
      ))}
    </div>
  );
}
