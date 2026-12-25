import type { KeyboardEvent as ReactKeyboardEvent, ReactNode } from "react";
import { Stack, Box, Text } from "@/ds";
import cx from "clsx";
import { IconFlame, IconSparkles } from "@tabler/icons-react";
import { PlanetAbilityCard } from "../PlanetAbilityCard";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { PlanetDetailsCard } from "@/domains/cards/components/PlanetDetailsCard";
import {
  ContextMenu,
  useContextMenu,
  type ContextMenuItem,
} from "@/shared/ui/ContextMenu/ContextMenu";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useIsHost } from "@/domains/network/useNetworkMe";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { useGameData } from "@/state/useGameContext";
import styles from "./PlanetCard.module.css";
import { PlanetCardCore, usePlanetCardModel } from "@/shared/ui/PlanetCard";
import { relicPlanetId, type PseudoPlanetValues } from "@/shared/ui/PlanetCard";
import { RelicCard } from "../Relic/RelicCard";
import { useAppStore } from "@/state/appStore";
import { useDisclosure } from "@/hooks/useDisclosure";
import { isMobileDevice } from "@/utils/isTouchDevice";
import { getPlanetTileBackground } from "./planetTileBackground";
import { fallbackAsset } from "@/shared/assets/resolveAsset";
import { tileArtFallbackUrl } from "@/shared/assets/tileArt";
import { lowPriorityImageProps } from "@/shared/ui/imageLoading";
import { searchKey, searchTarget } from "@/domains/search/searchKeys";
import { stationConvertView } from "./stationConvert";

type Props = {
  planetId: string;
  /** Overrides the exhausted state read from the map tile. */
  isExhausted?: boolean;
  /** Tryb wyboru (np. płatność w produkcji): klik woła to zamiast otwierać kartę szczegółów. */
  onPick?: () => void;
  /** Zaznaczenie w trybie wyboru (złota ramka). */
  picked?: boolean;
  /** Live values of a relic pseudo-planet (The Triad); real planets ignore them. */
  values?: PseudoPlanetValues;
  /**
   * Właściciel karty (``discordId``) - przyjmowany dla zgodności wywołań. The right-click menu
   * ("Exhaust / Ready" + the space station's commodity conversion) acts for the desk player.
   */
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
        onError={(event) => {
          fallbackAsset(event.currentTarget, "src", tileArtFallbackUrl);
        }}
      />
    </Box>
  );
}

/**
 * The narrow planet card of the player rack and every spend picker: a tile cut
 * from the planet's own art. All planet content — values, skips, attachment
 * corner, legendary strip — comes from the shared `PlanetCardCore`, so the
 * rack, the details popover and the invasion window show the same planet.
 * A click opens its information, Shift + click moves the map to it.
 */
export function PlanetCard({
  planetId,
  isExhausted: isExhaustedProp,
  onPick,
  picked = false,
  values,
}: Props) {
  const { opened, setOpened, toggle } = useDisclosure(false);
  const model = usePlanetCardModel(planetId, { isExhausted: isExhaustedProp, values });
  const pseudoRelic = relicPlanetId(planetId);
  const setHoveredPlanetId = useAppStore((state) => state.setHoveredPlanetId);
  const setScrollToPlanetId = useAppStore((state) => state.setScrollToPlanetId);
  const gameData = useGameData();
  const desk = useDeskPlayer();
  const isHost = useIsHost();
  const { togglePlanetExhaust, stationConvertCommodities } = useBoardEditor();
  const menu = useContextMenu();

  if (!model) return null;

  const tileBackground = isMobileDevice()
    ? null
    : getPlanetTileBackground(model.data);
  const searchAttributes = searchTarget(searchKey("planet", planetId));

  // Right-click menu (the "Exhaust / Ready" menu of the player panel): the host may flip a
  // planet's exhausted state, and a controlled space station may be exhausted to convert the
  // player's commodities (R_space_stations notes/6). Pick mode (spending) has no menu - the
  // click belongs to the picker there.
  const commodities =
    gameData?.playerData?.find((p) => p.faction === desk?.faction)?.commodities ?? 0;
  const station = stationConvertView({
    planet: model.data,
    controlledBy: model.controlledBy,
    viewerFaction: desk?.faction ?? null,
    exhausted: model.isExhausted,
    commodities,
  });
  const menuItems: ContextMenuItem[] =
    onPick
      ? []
      : [
          ...(isHost && desk?.discordId && !model.isPseudoPlanet
            ? [
                {
                  label: model.isExhausted ? "Ready (refresh)" : "Exhaust",
                  icon: <IconFlame size={14} />,
                  onSelect: () => void togglePlanetExhaust(desk.discordId, planetId),
                },
              ]
            : []),
          ...(station.show && desk?.faction && !model.isPseudoPlanet
            ? [
                {
                  label: "Exhaust station: convert commodities to trade goods",
                  icon: <IconSparkles size={14} />,
                  disabled: station.disabled,
                  onSelect: () => void stationConvertCommodities(desk.faction, planetId),
                },
              ]
            : []),
        ];

  const planetCardContent = (
    <>
      <SmoothPopover opened={opened} onChange={setOpened}>
        <SmoothPopover.Target>
          <Stack
            onClick={(event) => {
              if (onPick) onPick();
              else if (event.shiftKey) setScrollToPlanetId(planetId);
              else toggle();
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
            onContextMenu={menuItems.length > 0 ? menu.onContextMenu : undefined}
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
          {pseudoRelic ? (
            <RelicCard relicId={pseudoRelic} />
          ) : (
            <PlanetDetailsCard planetId={planetId} planetTile={model.tile} />
          )}
        </SmoothPopover.Dropdown>
      </SmoothPopover>
      {menuItems.length > 0 && (
        <ContextMenu
          position={menu.position}
          items={menuItems}
          onClose={menu.close}
          title={model.name}
        />
      )}
    </>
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
      onMouseEnter={() => setHoveredPlanetId(planetId)}
      onMouseLeave={() => setHoveredPlanetId(null)}
    >
      {planetCardContent}
      <PlanetAbilityCard
        planetId={planetId}
        abilityName={model.legendaryAbilityName!}
        abilityText={model.legendaryAbilityText!}
        actionCards={model.tile?.actionCards}
        joinedRight
      />
    </div>,
  );
}
