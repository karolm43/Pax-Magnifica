import type { CSSProperties, ReactNode, Ref } from "react";
import { Box, Group, Stack, Text } from "@/ds";
import classes from "@/shared/ui/map/MapUI.module.css";
import type { useGameData } from "@/state/useGameContext";
import { ScoreTracker } from "@/domains/objectives/components";
import ExpandedPublicObjectives from "@/domains/objectives/components/PublicObjectives/ExpandedPublicObjectives";
import { ScoreLawsRow } from "@/domains/objectives/components/ScoreLawsRow/ScoreLawsRow";
import { PlayerDeck } from "@/domains/player/components/deck/PlayerDeck";
import { ScaledContent } from "@/shared/ui/ScaledContent";
import { filterPlayersWithAssignedFaction } from "@/entities/game/playerUtils";
import { computePanelsZoom } from "@/utils/zoom";
import { AREAS_SCROLLER_ATTR, JUMP_OBJECTIVES_ATTR } from "@/domains/navigation/tableNav";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";

type GameData = NonNullable<ReturnType<typeof useGameData>>;

function HudSection({
  isMobile,
  innerStyle,
  children,
}: {
  isMobile: boolean;
  innerStyle: CSSProperties;
  children: ReactNode;
}) {
  return (
    <ScaledContent
      zoom={computePanelsZoom()}
      innerStyle={innerStyle}
      enabled={isMobile}
      className={classes.hudSection}
    >
      {children}
    </ScaledContent>
  );
}

function HudTitle({ gameData }: { gameData: GameData }) {
  return (
    <Group align="baseline" gap={12} wrap="nowrap" className={classes.hudTitle}>
      <Text span className={classes.hudRoundLabel}>
        Round
      </Text>
      <Text span className={classes.hudRoundNumeral}>
        {String(gameData.gameRound ?? 1).padStart(2, "0")}
      </Text>
      {gameData.gameName && (
        <Text span className={classes.hudGameName}>
          {gameData.gameName}
          {gameData.gameCustomName && ` — ${gameData.gameCustomName}`}
        </Text>
      )}
      <span className={classes.hudRule} />
    </Group>
  );
}

/**
 * The deck under the board. Horizontal padding belongs to its sections so
 * every block lines up on one margin; the player-area column resolves to the
 * widest card so data groups align vertically.
 */
export function BoardHud({
  gameData,
  bleedBottom,
  isMobile,
  ref,
}: {
  gameData: GameData | undefined;
  bleedBottom: number;
  isMobile: boolean;
  ref?: Ref<HTMLDivElement>;
}) {
  const contentWidth = isMobile ? "1300px" : "2150px";
  const areaStyles = isMobile
    ? { width: contentWidth }
    : { minWidth: contentWidth };
  // On a computer a row is as wide as the screen, and wider only when its planets need it.
  const playerAreaStyles = { minWidth: isMobile ? contentWidth : "100%" };

  return (
    <Box
      ref={ref}
      className={classes.bottomHud}
      {...tutorialTarget(TUTORIAL_TARGETS.boardHud)}
      style={{ "--board-bleed-bottom": `${bleedBottom}px` } as CSSProperties}
    >
      <Box className={classes.bottomHudBody}>
        {gameData && (
          <HudSection isMobile={isMobile} innerStyle={areaStyles}>
            <Stack
              gap="md"
              {...{ [JUMP_OBJECTIVES_ATTR]: "" }}
              {...tutorialTarget(TUTORIAL_TARGETS.objectives)}
            >
              <HudTitle gameData={gameData} />
              <Box className={classes.hudFitScreen}>
                <ScoreTracker
                  playerData={gameData.playerData}
                  vpsToWin={gameData.vpsToWin || 10}
                />
              </Box>
              <Box className={classes.hudFitScreen}>
                <ExpandedPublicObjectives
                  objectives={gameData.objectives}
                  playerData={gameData.playerData}
                />
              </Box>
              <Box className={classes.hudFitScreen}>
                <ScoreLawsRow
                  playerData={gameData.playerData}
                  objectives={gameData.objectives}
                  lawsInPlay={gameData.lawsInPlay}
                />
              </Box>
            </Stack>
          </HudSection>
        )}

        {/* The deck is wider than the screen: it pans inside its own scroller so
            the HUD itself stays screen-sized whatever the map zoom is. */}
        <Box
          className={classes.hudScrollX}
          {...{ [AREAS_SCROLLER_ATTR]: "" }}
          {...tutorialTarget(TUTORIAL_TARGETS.players)}
        >
          <HudSection isMobile={isMobile} innerStyle={playerAreaStyles}>
            <PlayerDeck
              players={filterPlayersWithAssignedFaction(gameData?.playerData ?? [])}
              vpsToWin={gameData?.vpsToWin || 10}
            />
          </HudSection>
        </Box>
      </Box>
    </Box>
  );
}
