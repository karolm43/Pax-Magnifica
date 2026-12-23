import { useLayoutEffect } from "react";
import { useGameState } from "@/api/useGameState";
import { ChronicleBook } from "@/domains/chronicle";
import { TurnDialogs } from "@/domains/game-shell/components/TurnControls/TurnDialogs";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { useTurnActions } from "@/domains/game-shell/components/TurnControls/useTurnActions";
import { useTableView } from "@/domains/navigation/useTableView";
import { useStrategyPicker } from "@/shared/ui/StrategyCardPicker/useStrategyPicker";
import { useAppStore } from "@/state/appStore";
import { FullLog } from "./Log";
import { MapTools } from "./MapTools";
import { MyCard } from "./MyCard";
import { Seats } from "./Seats";
import { StrategyPick } from "./StrategyPick";
import { Side } from "./Tactical";
import { Wheel } from "./Wheel";
import "./gameScreen.css";

/**
 * The desktop game screen round the board (T-0867, style D): seats and the own strategy card on the
 * left, the log with the tactical action under it and the action wheel on the right, the strategy cards
 * over the board while they are picked. `TopBar` is mounted by the page, over every tab. Over the player
 * areas everything here stays mounted and slides out (`[data-hud-side]` in gameScreen.css); only an
 * opened tactical panel stays.
 */
export function GameScreen({ gameId, onFit }: { gameId: string; onFit: () => void }) {
  const areas = useTableView() === "areas";
  const desk = useDeskPlayer();
  const picker = useStrategyPicker();
  const turn = useTurnActions();
  const { data: state } = useGameState(gameId);
  const fullLog = useAppStore((s) => s.activityPanelOpen);
  // The columns' measures and the places of the shared windows follow this flag (gameScreen.css).
  useLayoutEffect(() => {
    document.documentElement.dataset.gameScreen = areas ? "areas" : "board";
  }, [areas]);
  useLayoutEffect(() => () => { delete document.documentElement.dataset.gameScreen; }, []);
  return (
    <>
      {state?.phase === "strategy" && !picker.allPicked && <StrategyPick picker={picker} areas={areas} />}
      <Seats />
      {desk && <MyCard desk={desk} turn={turn} />}
      <MapTools onFit={onFit} />
      <Side />
      {turn && <Wheel t={turn} picker={picker} />}
      {turn && <TurnDialogs t={turn} />}
      {fullLog && <FullLog />}
      <ChronicleBook />
    </>
  );
}
