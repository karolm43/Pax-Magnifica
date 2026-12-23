import { Stack, Text, Image } from "@/ds";
import cx from "clsx";
import { useDisclosure } from "@/hooks/useDisclosure";
import { usePlanetAbilityExhausted } from "@/hooks/usePlanetAbilityExhausted";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { PlanetAbilityDetailsCard } from "@/domains/cards/components/PlanetAbilityDetailsCard/PlanetAbilityDetailsCard";
import styles from "./PlanetAbilityCard.module.css";
import { assetUrl } from "@/shared/assets/resolveAsset";

type Props = {
  planetId: string;
  abilityName: string;
  abilityText: string;
  actionCards?: string[];
  joinedRight?: boolean;
};

export function PlanetAbilityCard({
  planetId,
  abilityName,
  abilityText,
  actionCards,
  joinedRight = false,
}: Props) {
  const { opened, setOpened, toggle } = useDisclosure(false);
  const exhausted = usePlanetAbilityExhausted(planetId);

  return (
    <SmoothPopover opened={opened} onChange={setOpened}>
      <SmoothPopover.Target>
        <Stack
          onClick={toggle}
          title={`${abilityName}${exhausted ? ": exhausted" : ""}`}
          className={cx(
            styles.mainStack,
            styles.abilityCard,
            joinedRight && styles.joinedRight,
            exhausted && styles.exhausted
          )}
        >
          <Stack className={styles.bottomStack}>
            <Image
              src={assetUrl("/planet_cards/pc_legendary_rdy.png")}
              className={styles.legendaryIcon}
            />
            <div style={{ flex: 1 }} />
            <Text className={styles.planetName}>Ability</Text>
          </Stack>
        </Stack>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown>
        <PlanetAbilityDetailsCard
          planetId={planetId}
          abilityName={abilityName}
          abilityText={abilityText}
          actionCards={actionCards}
        />
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}
