import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import type { PlayerData } from "@/entities/data/types";
import { CommandTokenStack } from "./CommandTokenStack";
import { UnitDragGhost } from "./UnitDragGhost";
import { useTokenDrag } from "./hooks/useTokenDrag";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./TacticPool.module.css";

type Props = { player: PlayerData; faction: string; colorAlias: string };

/** Tactic pool in a player's stat hex; the viewer's own one gives tokens to the hand. */
export function TacticPool(props: Props) {
  const viewer = useViewerSeat();
  // A spectator has no pool of their own, only a seat the board is turned to (T-0932).
  const spectator = useIsSpectator();
  if (!spectator && viewer?.faction === props.faction) return <OwnTacticPool {...props} />;
  return (
    <CommandTokenStack
      name="Tactic"
      count={props.player.tacticalCC}
      colorAlias={props.colorAlias}
      faction={props.faction}
      type="command"
    />
  );
}

function OwnTacticPool({ player, faction, colorAlias }: Props) {
  const { dragRef, ghost, enabled } = useTokenDrag(player);
  return (
    <div
      ref={dragRef}
      className={styles.pool}
      {...tutorialTarget(TUTORIAL_TARGETS.tacticPool)}
      role="group"
      aria-label={`Tactic pool: ${player.tacticalCC}`}
      data-draggable={enabled || undefined}
      title={enabled ? "Drag onto a system to activate it" : undefined}
    >
      <CommandTokenStack
        name="Tactic"
        count={player.tacticalCC}
        colorAlias={colorAlias}
        faction={faction}
        type="command"
        topTokenClassName={styles.topToken}
        topTokenHeld={ghost !== null}
      />
      <UnitDragGhost ghost={ghost} faction={faction} colorAlias={colorAlias} />
    </div>
  );
}
