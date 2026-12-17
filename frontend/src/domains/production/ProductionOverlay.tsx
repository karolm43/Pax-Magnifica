import { useEffect } from "react";
import { createPortal } from "react-dom";
import { useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { IconBuildingFactory2, IconMinimize } from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useAfterDice } from "@/domains/dice/diceGate";
import { buttonClass } from "@/ds";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { useCanActAs, useNetworkMe } from "@/domains/network/useNetworkMe";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { ActionPanelFrame } from "@/domains/game-shell/components/TacticalActionWindow/ActionPanelFrame";
import frameStyles from "@/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css";
import { useGameData } from "@/state/useGameContext";
import { useAppStore } from "@/state/appStore";
import { getTileById } from "@/entities/lookup/systems";
import { usePillTray } from "@/shared/ui/PillTray";
import { ProductionPanelBody, productionViewKey } from "./ProductionPanelBody";
import { useProductionView, type ProductionBody } from "./useProduction";
import styles from "./ProductionOverlay.module.css";

/**
 * Granted-production host (T-0641): a production granted by a card/ability outside the tactical
 * PRODUCTION step mounts the same `ProductionPanelBody` inside the same action-panel frame
 * (`ActionPanelFrame`), at the same anchor. Tactical production lives inside `TacticalActionWindow`
 * (the action panel already on screen), so this host stays out of its way while the panel owns the
 * step. Only the producing player's seat sees it; spectators/bystanders see nothing. A card grant
 * during combat mounts in #root on `--z-grant-window` (2950), below the battle's KEEPS_HAND scene
 * portal layer (`--z-scene-portal` 3000) and the hand dock (3050): the battle stays visible and
 * is never covered by this panel (T-0569 re-check; T-0662 user order dock > battle > grant).
 */
export function ProductionOverlay() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const queryClient = useQueryClient();
  const spectator = useIsSpectator();
  const { data: me } = useNetworkMe();
  const desk = useDeskPlayer();
  const canActAs = useCanActAs();
  const hidden = useAppStore((s) => s.productionHidden);
  const setHidden = useAppStore((s) => s.setProductionHidden);
  const grantOpen = gameState?.productionGrant != null;
  const { data: view } = useProductionView(grantOpen);

  // The action panel renders for the turn player's client (never a spectator). While it owns the
  // tactical PRODUCTION step, the granted-production host must not mount a second frame.
  const activeSystem = gameState?.activeSystem ?? null;
  const turnColor = gameState?.activeTurnPlayer ?? gameState?.activePlayer ?? null;
  const panelShown =
    activeSystem !== null &&
    !spectator &&
    !(me?.network && desk && turnColor && desk.color !== turnColor);
  const tacticalOwned = gameState?.tacticalStep === "PRODUCTION" && panelShown;
  const active = grantOpen && !tacticalOwned;

  // Any game-state change (a payment, another player's move) refreshes the production view.
  useEffect(() => {
    if (active) {
      void queryClient.invalidateQueries({ queryKey: ["production"] });
      void queryClient.invalidateQueries({ queryKey: ["fleetPool"] });
    }
  }, [gameState, active, queryClient]);

  // A grant opens the panel at once (the player just picked it); once it ends the next grant
  // starts closed and is reopened by its own trigger.
  useEffect(() => {
    if (grantOpen) setHidden(false);
  }, [grantOpen, setHidden]);
  useEffect(() => {
    if (!grantOpen && !hidden) setHidden(true);
  }, [grantOpen, hidden, setHidden]);

  // A production opened by a hero / card waits until its key moment has played (``diceGate``).
  const ready = useAfterDice(active && view?.active ? `${view.playerId}@${view.position}` : "");

  if (!active || spectator || !view?.active || !canActAs(view.playerId) || !ready) return null;
  if (hidden) {
    return <ReturnPill onOpen={() => setHidden(false)} />;
  }
  return <ProductionGrantWindow key={productionViewKey(view)} view={view} />;
}

function ProductionGrantWindow({ view }: { view: ProductionBody }) {
  const gameData = useGameData();
  const setHidden = useAppStore((s) => s.setProductionHidden);
  const tile = gameData?.tiles?.[view.position];
  const systemName = tile
    ? (getTileById(tile.systemId)?.name ?? view.position)
    : view.position;
  const label = `${view.position} · ${systemName}`;
  return (
    <ActionPanelFrame
      label={`Production in ${systemName}`}
      heading={`Production · ${label}`}
      icon={<IconBuildingFactory2 size={15} aria-hidden="true" />}
      className={styles.overlay}
      asideProps={{
        "data-grant-window": "",
        "data-production": "",
        // T-0569: a pending battle / Galactic Council sees this visible panel and offers its
        // "waiting" pill. The hidden state returns ReturnPill instead, so it drops the marker.
        "data-covering-window": "",
        "data-chrome": "",
      }}
      headExtra={
        <button
          type="button"
          className={buttonClass("default", "xs")}
          data-no-drag
          onClick={() => setHidden(true)}
          title="Hide the panel and look at the map"
        >
          <IconMinimize size={13} aria-hidden="true" /> Hide
        </button>
      }
      bodyClassName={`${frameStyles.windowBody} ${styles.grantBody}`}
    >
      <ProductionPanelBody view={view} />
    </ActionPanelFrame>
  );
}

/**
 * "Open production": joins the shared pill tray (T-0457) next to minimized window pills, so it
 * never sits on top of them. A hidden grant window leaves this pill as the only way back in, so
 * it must stay above the battle window too (T-0440): the tray's layer (--z-minimized-pill) is.
 */
function ReturnPill({ onOpen }: { onOpen: () => void }) {
  const tray = usePillTray();
  if (!tray) return null;
  return createPortal(
    <button
      type="button"
      className={buttonClass("primary", "lg", styles.returnPill)}
      onClick={onOpen}
    >
      <IconBuildingFactory2 size={16} aria-hidden="true" />
      Open production
    </button>,
    tray,
  );
}

export default ProductionOverlay;
