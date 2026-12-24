import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { IconBuildingFactory2, IconMinimize } from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useAfterDice } from "@/domains/dice/diceGate";
import { SceneHeading, buttonClass } from "@/ds";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { useCanActAs, useNetworkMe } from "@/domains/network/useNetworkMe";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { ActionPanelFrame } from "@/domains/game-shell/components/TacticalActionWindow/ActionPanelFrame";
import frameStyles from "@/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css";
import { usePlayerLook } from "@/domains/invasion/invasionUi";
import { KEEPS_HAND } from "@/hooks/useDecisionZone";
import { useGameData } from "@/state/useGameContext";
import { useAppStore } from "@/state/appStore";
import { getTileById } from "@/entities/lookup/systems";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { usePillTray } from "@/shared/ui/PillTray";
import { isMobileDevice } from "@/utils/isTouchDevice";
import { ProductionPanelBody, productionViewKey } from "./ProductionPanelBody";
import { useProductionView, type ProductionBody } from "./useProduction";
import styles from "./ProductionOverlay.module.css";

const PRODUCTION_BG = "/static/extra/production_bg_old.jpg";

/**
 * Production on the desktop is one large scene (T-0877), the same for the tactical PRODUCTION step
 * and for a production granted by a card or an ability. Only the producing player's seat sees it;
 * spectators/bystanders see nothing. It stays in #root on `--z-grant-window` (2950), below the battle's
 * scene layer (`--z-scene-portal` 3000) and the hand dock (3050): a grant during combat never covers
 * the battle (T-0569, T-0662: dock > battle > production), and the hand pays for the order.
 *
 * On the phone the tactical step is built inside `TacticalActionWindow` and only a grant opens
 * here, in the action-panel frame (T-0641).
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
  const phone = isMobileDevice();
  const hidden = useAppStore((s) => s.productionHidden);
  const setHidden = useAppStore((s) => s.setProductionHidden);

  // The tactical step belongs to the turn player's client (never a spectator).
  const activeSystem = gameState?.activeSystem ?? null;
  const turnColor = gameState?.activeTurnPlayer ?? gameState?.activePlayer ?? null;
  const panelShown =
    activeSystem !== null &&
    !spectator &&
    !(me?.network && desk && turnColor && desk.color !== turnColor);
  const tactical = gameState?.tacticalStep === "PRODUCTION" && panelShown;
  const grantOpen = gameState?.productionGrant != null;
  const active = phone ? grantOpen && !tactical : grantOpen || tactical;
  const { data: view } = useProductionView(active);

  // Any game-state change (a payment, another player's move) refreshes the production view.
  useEffect(() => {
    if (active) {
      void queryClient.invalidateQueries({ queryKey: ["production"] });
      void queryClient.invalidateQueries({ queryKey: ["fleetPool"] });
    }
  }, [gameState, active, queryClient]);

  // A new production opens at once (the player just picked it, or came to the step); once it ends
  // the next one starts closed and is opened by its own trigger.
  useEffect(() => {
    if (active) setHidden(false);
  }, [active, grantOpen, setHidden]);
  useEffect(() => {
    if (!active && !hidden) setHidden(true);
  }, [active, hidden, setHidden]);

  // A production opened by a hero / card waits until its key moment has played (``diceGate``).
  const ready = useAfterDice(active && view?.active ? `${view.playerId}@${view.position}` : "");

  if (!active || spectator || !view?.active || !canActAs(view.playerId) || !ready) return null;
  if (!phone) return <ProductionScene key={productionViewKey(view)} view={view} hidden={hidden} />;
  if (hidden) {
    return <ReturnPill onOpen={() => setHidden(false)} />;
  }
  return <ProductionGrantWindow key={productionViewKey(view)} view={view} />;
}

function useSystemName(position: string): string {
  const tile = useGameData()?.tiles?.[position];
  return tile ? (getTileById(tile.systemId)?.name ?? position) : position;
}

/**
 * The scene stays mounted while the player looks at the map, so the order and its payment wait as they
 * were left; its scene marks go, and the rest of the interface returns to its places.
 */
function ProductionScene({ view, hidden }: { view: ProductionBody; hidden: boolean }) {
  const look = usePlayerLook();
  const setHidden = useAppStore((s) => s.setProductionHidden);
  const [picking, setPicking] = useState(false);
  const scene = useRef<HTMLDivElement>(null);
  const away = hidden || picking;
  const systemName = useSystemName(view.position);
  // The scene takes the focus when it opens. It is not modal: the hand below it pays for the order.
  useEffect(() => {
    if (!away) scene.current?.focus({ preventScroll: true });
  }, [away]);
  return (
    <>
      <div
        ref={scene}
        role="dialog"
        aria-label={`Production in ${systemName}`}
        tabIndex={-1}
        hidden={away}
        className={`${styles.overlay} ${styles.scene}`}
        data-grant-window=""
        data-production=""
        // T-0569: a pending battle / Galactic Council sees a visible production and offers its "waiting" pill.
        {...(away ? {} : { "data-fullscreen-overlay": "", "data-covering-window": "", ...KEEPS_HAND })}
      >
        <div className={styles.backdrop} style={{ backgroundImage: `url("${PRODUCTION_BG}")` }} aria-hidden="true" />
        <SceneHeading
          icon={<IconBuildingFactory2 size={18} aria-hidden="true" />}
          title="Production"
          subtitle={[view.grant?.source, view.position, systemName].filter(Boolean).join(" · ")}
          who={
            view.faction ? (
              <>
                <CircularFactionIcon faction={view.faction} size={22} />
                {look(view.faction).name}
              </>
            ) : undefined
          }
          whoTitle="Producing player"
        >
          <button
            type="button"
            className={buttonClass("default", "sm")}
            onClick={() => setHidden(true)}
            title="Hide the production and look at the map"
          >
            <IconMinimize size={14} aria-hidden="true" /> Hide
          </button>
        </SceneHeading>
        <ProductionPanelBody view={view} scene onMapPick={setPicking} />
      </div>
      {hidden && <ReturnPill onOpen={() => setHidden(false)} />}
    </>
  );
}

/** Phone: a granted production in the action-panel frame. */
function ProductionGrantWindow({ view }: { view: ProductionBody }) {
  const setHidden = useAppStore((s) => s.setProductionHidden);
  const systemName = useSystemName(view.position);
  return (
    <ActionPanelFrame
      label={`Production in ${systemName}`}
      heading={`Production · ${view.position} · ${systemName}`}
      icon={<IconBuildingFactory2 size={15} aria-hidden="true" />}
      className={styles.overlay}
      asideProps={{
        "data-grant-window": "",
        "data-production": "",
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
 * never sits on top of them. A hidden production leaves this pill as the only way back in, so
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
