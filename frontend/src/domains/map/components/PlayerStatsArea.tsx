import { memo, type CSSProperties } from "react";
import { Group, Stack, Text } from "@/ds";
import { StrategyCardDetailsCard } from "@/domains/cards/components/StrategyCardDetailsCard";
import { StrategyCardSheet } from "@/domains/cards/components/StrategyCardSheet";
import { isMobileDevice } from "@/utils/isTouchDevice";
import { useDisclosure } from "@/hooks/useDisclosure";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import {
  TILE_HEIGHT,
  TILE_WIDTH,
  calculateStatTilePositions,
} from "@/entities/geometry/tilePositioning";
import { determineOpenSides } from "@/entities/game/tileAdjacency";
import {
  getColorAlias,
  getPrimaryColorCSS,
  getPrimaryColorWithOpacity,
} from "@/entities/lookup/colors";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { tokenArtNatural } from "@/shared/assets/tokenArt";
import {
  SC_COLORS,
  SC_NUMBER_COLORS,
} from "@/entities/data/strategyCardColors";
import InfluenceIcon from "@/shared/ui/InfluenceIcon";
import { FactionVoice, FactionVoiceBubble } from "@/domains/chat/FactionVoice";
import { CommandTokenStack } from "./CommandTokenStack";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import { TacticPool } from "./TacticPool";
import { PlayerStatsHex, buildStatHexagons } from "./PlayerStatsHex";
import { jumpToArea, jumpToSeatOnBoard } from "@/domains/navigation/tableNav";
import { usePanSafeClick } from "@/domains/navigation/usePanSafeClick";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./PlayerStatsArea.module.css";
import type { PlayerData } from "@/entities/data/types";
import { useFactionColors } from "@/hooks/useFactionColors";
import { useGameContext } from "@/state/useGameContext";
import { useFactionImageUrl } from "@/hooks/useFactionImages";
import cx from "clsx";
import { getPersonName, getPlayerFactionDisplayName } from "@/entities/game/playerUtils";

const ARMADA_IDS = new Set(["armada", "tfarmada"]);

function playerHasArmada(playerData: PlayerData): boolean {
  return [
    ...(playerData.abilities ?? []),
    ...(playerData.techs ?? []),
    ...(playerData.factionTechs ?? []),
  ].some((id) => ARMADA_IDS.has(id.toLowerCase().replace(/[^a-z0-9]/g, "")));
}

/** Długie nazwy frakcji (np. „THE EMBERS OF MUAAT") zmniejszamy, by mieściły się w kole. */
function factionNameFontSize(name: string): number {
  if (name.length <= 10) return 28;
  if (name.length <= 16) return 24;
  if (name.length <= 24) return 20;
  return 17;
}

/** The initiative numeral on the plate; a click opens the card's text. */
function StrategyCardNumber({
  initiative,
  isExhausted,
  className,
  style,
}: {
  initiative: number;
  isExhausted?: boolean;
  className: string;
  style: CSSProperties;
}) {
  const { opened, setOpened, toggle } = useDisclosure(false);

  const numeral = (
    <Text
      component="button"
      type="button"
      className={className}
      c={isExhausted ? "gray.5" : SC_NUMBER_COLORS[SC_COLORS[initiative]]}
      style={style}
      aria-expanded={opened}
      aria-label={`Strategy card ${initiative}`}
      onClick={toggle}
    >
      {initiative}
    </Text>
  );

  if (isMobileDevice()) {
    return (
      <>
        {numeral}
        <StrategyCardSheet
          initiative={initiative}
          opened={opened}
          onClose={() => setOpened(false)}
        />
      </>
    );
  }

  return (
    <SmoothPopover opened={opened} onChange={setOpened}>
      <SmoothPopover.Target>{numeral}</SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <StrategyCardDetailsCard initiative={initiative} />
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

/** The name hex itself: the way to this player's area. Lies under the numeral and the Say token. */
export function AreaButton({
  faction,
  name,
  color,
  own = false,
  style,
}: {
  faction: string;
  name: string;
  color: string | undefined;
  /** The viewer's own field (the screen tour points at it). */
  own?: boolean;
  style?: CSSProperties;
}) {
  const press = usePanSafeClick((event) =>
    event.shiftKey ? jumpToSeatOnBoard(faction) : jumpToArea(faction),
  );
  return (
    <button
      type="button"
      className={styles.areaButton}
      style={{ ...style, "--seat-tint": color } as CSSProperties}
      aria-label={`Go to ${name}'s player area`}
      title={`Go to ${name}'s player area`}
      {...(own ? tutorialTarget(TUTORIAL_TARGETS.ownField) : {})}
      {...press}
    />
  );
}

type PlayerStatsAreaProps = {
  faction: string;
  playerData: PlayerData;
  statTilePositions: string[];
};

export const PlayerStatsArea = memo(function PlayerStatsArea({
  faction,
  playerData,
  statTilePositions,
}: PlayerStatsAreaProps) {
  const enhancedData = useGameContext();
  const viewer = useViewerSeat();
  const factionUrl = useFactionImageUrl(faction);
  const factionColorMap = useFactionColors();

  if (!enhancedData || !statTilePositions?.length) return null;

  const {
    vpsToWin = 10,
    ringCount = 3,
    tilePositions: gameTilePositions,
    boardTurns = 0,
  } = enhancedData;
  const color = factionColorMap[faction]?.color || playerData.color;
  const colorAlias = getColorAlias(color);

  const tilePositions = calculateStatTilePositions(
    statTilePositions,
    ringCount,
    gameTilePositions,
    boardTurns,
  );
  const { hexagons, svgBounds } = buildStatHexagons(
    tilePositions,
    faction,
    determineOpenSides(statTilePositions, boardTurns),
  );
  const borderColor = getPrimaryColorWithOpacity(color, 0.8);
  const factionDisplayName = getPlayerFactionDisplayName(playerData).toUpperCase();

  const backgroundTint = playerData.active
    ? "rgba(34, 197, 94, 0.4)"
    : playerData.passed
      ? "rgba(239, 68, 68, 0.4)"
      : undefined;

  const [firstHex, secondHex, thirdHex] = hexagons;

  const numScoredSecrets = playerData.secretsScored
    ? Object.values(playerData.secretsScored).length
    : 0;
  const hasArmadaBonus = playerHasArmada(playerData);

  return (
    // `display: contents` keeps every child positioned against the map; the wrapper only marks
    // the seat's stat area as board HUD, which the trailer's cinema view hides (cleanView.css).
    <div data-board-hud style={{ display: "contents" }}>
      <PlayerStatsHex
        hexagons={hexagons}
        svgBounds={svgBounds}
        faction={faction}
        borderColor={borderColor}
        backgroundTint={backgroundTint}
      />

      {firstHex && !isMobileDevice() && (
        <AreaButton
          faction={faction}
          name={getPlayerFactionDisplayName(playerData)}
          color={getPrimaryColorCSS(color)}
          own={viewer?.faction === faction}
          style={{
            left: firstHex.cx - TILE_WIDTH / 2,
            top: firstHex.cy - TILE_HEIGHT / 2,
            width: TILE_WIDTH,
            height: TILE_HEIGHT,
          }}
        />
      )}

      {firstHex && (
        <div
          className={styles.playerOverlay}
          style={{
            left: firstHex.cx - 140,
            top: firstHex.cy - 140,
          }}
        >
          <div
            className={styles.backgroundImage}
            style={{
              backgroundImage: `url(${factionUrl})`,
            }}
          />
          <div className={styles.textContainer}>
            <div
              className={styles.factionName}
              style={{
                color: getPrimaryColorCSS(color),
                fontSize: factionNameFontSize(factionDisplayName),
              }}
            >
              {factionDisplayName}
            </div>

            {getPersonName(playerData) && (
              <div className={styles.playerName}>{getPersonName(playerData)}</div>
            )}

            <Group gap={1} justify="center" style={{ position: "relative" }}>
              {playerData.hasZeroToken && (
                <img
                  src={assetUrl("/player_area/pa_foresight.webp")}
                  alt="Zero Token"
                  className={styles.zeroTokenImage}
                />
              )}
              {playerData.scs.map((sc, index) => (
                <StrategyCardNumber
                  key={sc}
                  initiative={sc}
                  isExhausted={playerData.exhaustedSCs?.includes(sc)}
                  className={cx(
                    styles.strategyCard,
                    playerData.hasZeroToken && styles.strategyCardWithZeroToken,
                  )}
                  style={{
                    right: `${24 - index * 36}px`,
                    fontSize: `${!playerData.hasZeroToken ? 64 : 48 - (playerData.scs.length - 1)}px`,
                  }}
                />
              ))}
            </Group>

            {playerData.numScoreableSecrets > 0 && (
              <Group gap={0} justify="center">
                {Array.from({ length: numScoredSecrets }, (_, index) => (
                  <img
                    key={`scored-${index}`}
                    src={assetUrl("/player_area/pa_so-icon_scored.png")}
                    alt="Scored Secret"
                  />
                ))}

                {Array.from(
                  {
                    length: playerData.numUnscoredSecrets || 0,
                  },
                  (_, index) => (
                    <img
                      key={`unscored-${index}`}
                      src={assetUrl("/player_area/pa_so-icon_hand.png")}
                      alt="Secret in Hand"
                    />
                  ),
                )}

                {Array.from(
                  {
                    length: Math.max(
                      0,
                      playerData.numScoreableSecrets -
                        numScoredSecrets -
                        (playerData.numUnscoredSecrets || 0),
                    ),
                  },
                  (_, index) => (
                    <img
                      key={`empty-${index}`}
                      src={assetUrl("/player_area/pa_so-icon_hand.png")}
                      alt="Empty Secret Slot"
                      style={{ opacity: 0.2 }}
                    />
                  ),
                )}
              </Group>
            )}

            {/* Punkty + komunikaty frakcji (żeton tylko u własnego gracza) — w środku heksu. */}
            <div className={styles.victoryRow}>
              {playerData.totalVps !== undefined && (
                <div className={styles.victoryPoints}>
                  {playerData.totalVps} / {vpsToWin} VP
                </div>
              )}
              <FactionVoice
                playerId={playerData.discordId}
                faction={faction}
                factionName={getPlayerFactionDisplayName(playerData)}
                variant="map"
              />
            </div>
          </div>
          {/* Dymek z kwestią frakcji przy głównym polu (widzą wszyscy); zawsze w oknie. */}
          <FactionVoiceBubble
            playerId={playerData.discordId}
            author={getPlayerFactionDisplayName(playerData)}
          />
        </div>
      )}

      {secondHex &&
        (playerData.tacticalCC > 0 ||
          playerData.fleetCC > 0 ||
          hasArmadaBonus ||
          !!playerData.mahactEdict?.length ||
          playerData.strategicCC > 0) && (
          <div
            className={styles.commandCountersOverlay}
            style={{
              left: secondHex.cx,
              top: secondHex.cy,
            }}
          >
            <Stack gap={0}>
              <TacticPool player={playerData} faction={faction} colorAlias={colorAlias} />
              <CommandTokenStack
                name="Fleet"
                count={playerData.fleetCC}
                colorAlias={colorAlias}
                faction={faction}
                type="fleet"
                mahactEdict={playerData.mahactEdict}
                hasArmadaBonus={hasArmadaBonus}
              />
              <CommandTokenStack
                name="Strategy"
                count={playerData.strategicCC}
                colorAlias={colorAlias}
                faction={faction}
                type="command"
              />
            </Stack>
          </div>
        )}

      {thirdHex && (
        <div
          className={styles.tradeGoodsOverlay}
          style={{
            left: thirdHex.cx,
            top: thirdHex.cy,
          }}
        >
          {(playerData.active || playerData.passed) && (
            <div
              className={`${styles.playerStatusText} ${
                playerData.active
                  ? styles.playerStatusActive
                  : styles.playerStatusPassed
              }`}
            >
              {playerData.active ? "ACTIVE" : "PASSED"}
            </div>
          )}

          <Group gap="md" align="center" className={styles.tradeGoodsGroup}>
            <div className={styles.tradeGoodsContainer}>
              <img
                src={assetUrl("/player_area/pa_cardbacks_tradegoods.png")}
                className={styles.tradeGoodsImage}
              />
              <Text size="24px" fw={600} c="white" ff="heading">
                {playerData.tg || 0}
              </Text>
            </div>

            <div className={styles.commoditiesContainer}>
              <img
                src={assetUrl("/player_area/pa_cardbacks_commodities.png")}
                className={styles.commoditiesImage}
              />
              <Text
                size="24px"
                fw={600}
                c="white"
                className={styles.commoditiesText}
                ff="heading"
              >
                {playerData.commodities || 0}/{playerData.commoditiesTotal || 0}
              </Text>
            </div>

            <div
              className={styles.actionCardsContainer}
              title={`${playerData.acCount || 0} action cards`}
            >
              <span
                role="img"
                aria-label="Action Cards"
                className={styles.actionCardsImage}
              />
              <Text size="24px" fw={600} c="white" ff="heading">
                {playerData.acCount || 0}
              </Text>
            </div>
          </Group>
          {/* Ekonomia planet: dostępne / łącznie (nie „optimal”). */}
          <div
            className={styles.economyRow}
            title="Resources and influence: available / total"
          >
            <span className={styles.economyItem}>
              <img src="/pa_resources.png" alt="Resources" />
              {playerData.resources ?? 0}/{playerData.totResources ?? 0}
            </span>
            <span className={styles.economyItem}>
              <InfluenceIcon size={18} />
              {playerData.influence ?? 0}/{playerData.totInfluence ?? 0}
            </span>
          </div>
          {playerData.isSpeaker && (
            <img
              {...tokenArtNatural("/tokens/token_speaker.png")}
              alt="Speaker Token"
            />
          )}
          {playerData.isTyrant && (
            <img
              {...tokenArtNatural("/tokens/token_tyrant.png")}
              alt="Tyrant Token"
            />
          )}
        </div>
      )}
    </div>
  );
});
