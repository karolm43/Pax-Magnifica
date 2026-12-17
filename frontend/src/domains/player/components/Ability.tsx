import { useDisclosure } from "@/hooks/useDisclosure";
import type { Ability as AbilityData } from "@/entities/data/types";
import { getAbility, getAbilityKind } from "@/entities/lookup/abilities";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { AbilityDetailsCard } from "@/domains/cards/components/AbilityDetailsCard";
import {
  ABILITY_KIND_LABEL,
  AbilityMark,
} from "@/domains/cards/components/AbilityMark";
import {
  ObjectLabel,
  ObjectShell,
} from "@/domains/player/components/silhouettes/ObjectShell";
import classes from "./Ability.module.css";

type Props = {
  id: string;
  /** Faction record override (Codex DS catalog; omitted = official lookups). */
  ability?: AbilityData;
  /** Accepted for API parity; the inscription has one weight. */
  strong?: boolean;
  /** Components library: the parent owns the popover so its detail survives a content-set change. */
  opened?: boolean;
  onOpenChange?: (opened: boolean) => void;
  keepOpen?: boolean;
};

/**
 * Faction ability as an inscription: a rule printed on the faction sheet, so
 * it carries no plate — only its kind mark, its name and an engraved rule.
 */
export function Ability({
  id,
  ability: abilityOverride,
  opened: controlledOpened,
  onOpenChange,
  keepOpen = false,
}: Props) {
  const disclosure = useDisclosure(false);
  const opened = controlledOpened ?? disclosure.opened;
  const setOpened = onOpenChange ?? disclosure.setOpened;
  const toggle = () => setOpened(!opened);
  const abilityData = abilityOverride ?? getAbility(id);
  if (!abilityData) return null;

  const kind = getAbilityKind(abilityData);

  return (
    <SmoothPopover
      opened={opened}
      onChange={setOpened}
      closeOnClickOutside={!keepOpen}
    >
      <SmoothPopover.Target>
        <ObjectShell
          className={classes.abl}
          state={kind}
          label={`${abilityData.name} (${ABILITY_KIND_LABEL[kind].toLowerCase()} ability)`}
          onClick={toggle}
        >
          <AbilityMark kind={kind} className={classes.mark} />
          <ObjectLabel>{abilityData.name}</ObjectLabel>
        </ObjectShell>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <AbilityDetailsCard abilityId={id} ability={abilityData} />
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}
