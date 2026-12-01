import type { KeyboardEvent as ReactKeyboardEvent, ReactNode } from "react";
import { Stack, Box, Text } from "@/ds";
import cx from "clsx";
import { PlanetAbilityCard } from "../PlanetAbilityCard";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { PlanetDetailsCard } from "@/domains/cards/components/PlanetDetailsCard";
import styles from "./PlanetCard.module.css";
import { PlanetCardCore, usePlanetCardModel } from "@/shared/ui/PlanetCard";
import { useAppStore } from "@/state/appStore";
import { useDisclosure } from "@/hooks/useDisclosure";
import { isMobileDevice } from "@/utils/isTouchDevice";
import { getPlanetTileBackground } from "./planetTileBackground";
import { lowPriorityImageProps } from "@/shared/ui/imageLoading";
import { searchKey, searchTarget } from "@/domains/search/searchKeys";

type Props = {
  planetId: string;
  legendaryAbilityExhausted?: boolean;
  /** Overrides the exhausted state read from the map tile. */
  isExhausted?: boolean;
  /** Tryb wyboru (np. płatność w produkcji): klik woła to zamiast otwierać kartę szczegółów. */
  onPick?: () => void;
  /** Zaznaczenie w trybie wyboru (złota ramka). */
  picked?: boolean;
  /** Właściciel — przyjmowany dla zgodności; menu prawego klawisza usunięte (stan obsługuje gra). */
  playerId?: string;
};

/** Tile art is a window at the head of the rack card. */
function PlanetDecorations({
  background,
}: {
  background: ReturnType<typeof getPlanetTileBackground>;
}) {
  if (!background) return null;

  return (
    <Box
      className={styles.tileArtMask}
      style={background.maskStyle}
      aria-hidden="true"
    >
      <img
        {...lowPriorityImageProps}
        className={styles.tileArtImage}
        src={background.src}
        alt=""
        style={background.imageStyle}
      />
    </Box>
  );
}

/**
 * The narrow planet card of the player rack and every spend picker: a tile cut
 * from the planet's own art. All planet content — values, skips, attachment
 * corner, legendary strip — comes from the shared `PlanetCardCore`, so the
 * rack, the details popover and the invasion window show the same planet.
 */
export function PlanetCard({
  planetId,
  legendaryAbilityExhausted = false,
  isExhausted: isExhaustedProp,
  onPick,
  picked = false,
}: Props) {
  const { opened, setOpened, toggle } = useDisclosure(false);
  const model = usePlanetCardModel(planetId, { isExhausted: isExhaustedProp });
  const setHoveredPlanetId = useAppStore((state) => state.setHoveredPlanetId);
  const setScrollToPlanetId = useAppStore((state) => state.setScrollToPlanetId);

  if (!model) return null;

  const tileBackground = isMobileDevice()
    ? null
    : getPlanetTileBackground(model.data);
  const searchAttributes = searchTarget(searchKey("planet", planetId));

  const planetCardContent = (
    <SmoothPopover opened={opened} onChange={setOpened}>
      <SmoothPopover.Target>
        <Stack
          onClick={() => {
            if (onPick) {
              onPick();
              return;
            }
            toggle();
            setScrollToPlanetId(planetId);
          }}
          role={onPick ? "button" : undefined}
          tabIndex={onPick ? 0 : undefined}
          aria-pressed={onPick ? picked : undefined}
          onKeyDown={
            onPick
              ? (event: ReactKeyboardEvent) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    onPick();
                  }
                }
              : undefined
          }
          onMouseEnter={() => setHoveredPlanetId(planetId)}
          onMouseLeave={() => setHoveredPlanetId(null)}
          {...(!model.hasLegendaryAbility && searchAttributes)}
          className={cx(
            styles.mainStack,
            model.isLegendary && styles.legendary,
            model.hasLegendaryAbility && styles.noRightRadius,
            model.isExhausted && styles.exhausted,
            model.planetIconSrc && styles.hasPlanetIcon,
            picked && styles.picked,
          )}
          style={{ ...model.cssVariables, ...model.planetIconStyle }}
        >
          <PlanetDecorations background={tileBackground} />
          <PlanetCardCore.AttachmentCorner model={model} />
          <Text className={styles.planetName}>{model.shortName}</Text>
          <PlanetCardCore.Values
            model={model}
            layout="stack"
            className={styles.planetValues}
          />
        </Stack>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown className={styles.popoverDropdown}>
        <PlanetDetailsCard planetId={planetId} planetTile={model.tile} />
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );

  // Panele wydawania (tryb wyboru): attachmenty widoczne pod kartą, bo klik nie otwiera szczegółów.
  const withAttachments = (content: ReactNode) =>
    onPick && model.attachments.length > 0 ? (
      <div className={styles.pickColumn}>
        {content}
        <PlanetCardCore.Attachments model={model} />
      </div>
    ) : (
      content
    );

  if (!model.hasLegendaryAbility) {
    return withAttachments(
      <>
        {planetCardContent}
      </>,
    );
  }

  return withAttachments(
    <div
      className={cx(
        styles.legendaryWrapper,
        model.isExhausted && styles.wrapperExhausted,
      )}
      style={model.cssVariables}
      {...searchAttributes}
      onClick={() => setScrollToPlanetId(planetId)}
      onMouseEnter={() => setHoveredPlanetId(planetId)}
      onMouseLeave={() => setHoveredPlanetId(null)}
    >
      {planetCardContent}
      <PlanetAbilityCard
        planetId={planetId}
        abilityName={model.legendaryAbilityName!}
        abilityText={model.legendaryAbilityText!}
        actionCards={model.tile?.actionCards}
        exhausted={legendaryAbilityExhausted}
        joinedRight
      />
    </div>,
  );
}
