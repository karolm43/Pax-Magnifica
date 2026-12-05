import { useEffect, useLayoutEffect, useMemo, useRef, type CSSProperties, type Ref } from "react";
import { IconHandGrab, IconHandStop } from "@tabler/icons-react";
import { useShallow } from "zustand/react/shallow";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import type { Point, PlayerData } from "@/entities/data/types";
import type { GameData } from "@/entities/game/types";
import { getColorAlias, getPrimaryColorCSS, getTextColor } from "@/entities/lookup/colors";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import { useSettingsStore } from "@/state/appStore";
import { boardGeometry, toBoardPoint, type BoardGeometry } from "./boardPoint";
import { HeldPieces } from "./HeldPieces";
import { usePresenceStore, type PlayerHand } from "./presenceStore";
import { usePresenceSender } from "./usePresenceSender";
import { getTableName } from "@/entities/game/playerUtils";
import styles from "./PlayerHands.module.css";

/** Time constant of the glide between two messages (they come every 50 ms). */
const GLIDE_MS = 45;
/** Closer than this (board units) the hand has arrived. */
const ARRIVED = 0.3;

/**
 * The other players' hands over the map (RULES.md 44.8). Lies over the unscaled board, inside its
 * scale, so every viewer's zoom, scroll and rotation apply by themselves. Local games: nothing.
 */
export function PlayerHands({ gameData, mapZoom }: { gameData: GameData; mapZoom: number }) {
  const { data: me } = useNetworkMe();
  if (!me?.network) return null;
  return <HandsLayer gameData={gameData} mapZoom={mapZoom} viewer={me.player_id} />;
}

function HandsLayer({
  gameData,
  mapZoom,
  viewer,
}: {
  gameData: GameData;
  mapZoom: number;
  viewer: string | null;
}) {
  const layerRef = useRef<HTMLDivElement | null>(null);
  const geometry = useMemo(() => boardGeometry(gameData), [gameData]);
  const seat = gameData.playerData.find((p) => p.discordId === viewer);
  usePresenceSender(layerRef, geometry, mapZoom, seat?.faction);

  const visible = useSettingsStore((s) => s.settings.showPlayerHands);
  const present = usePresenceStore(useShallow((s) => Object.keys(s.hands)));
  const players = visible
    ? gameData.playerData.filter((p) => p.discordId !== viewer && present.includes(p.discordId))
    : [];
  const nodes = useHandMovement(geometry, players.map((p) => p.discordId).join());

  return (
    <div
      ref={layerRef}
      className={styles.layer}
      style={{ "--hand-scale": 1 / mapZoom } as CSSProperties}
    >
      {players.map((player) => (
        <Hand
          key={player.discordId}
          player={player}
          color={gameData.factionColorMap[player.faction]?.color ?? player.color}
          ref={(node) => {
            if (node) nodes.set(player.discordId, node);
            return () => {
              nodes.delete(player.discordId);
            };
          }}
        />
      ))}
    </div>
  );
}

/**
 * Moves the hands outside React: the store is read directly and one animation frame loop writes
 * ``transform``; it runs only while a hand is on its way. Returns the registry of hand nodes.
 */
function useHandMovement(geometry: BoardGeometry, shown: string): Map<string, HTMLElement> {
  const nodes = useRef(new Map<string, HTMLElement>()).current;
  const places = useRef(new Map<string, Point>()).current;

  // A layout effect: a new hand must never be painted in the corner of the board.
  useLayoutEffect(() => {
    let frame = 0;
    let lastTime = 0;

    const put = (id: string, at: Point) => {
      places.set(id, at);
      const node = nodes.get(id);
      if (!node) return;
      node.style.transform = `translate3d(${at.x.toFixed(1)}px, ${at.y.toFixed(1)}px, 0)`;
      node.style.visibility = "visible";
    };
    const step = (time: number) => {
      // The first frame can carry a time from before the message that started the loop.
      const part = 1 - Math.exp(-Math.max(0, time - lastTime) / GLIDE_MS);
      lastTime = time;
      let moving = false;
      for (const [id, hand] of Object.entries(usePresenceStore.getState().hands)) {
        const target = toBoardPoint(hand.pointer, geometry);
        const at = places.get(id);
        if (!target || !at || (at.x === target.x && at.y === target.y)) continue;
        const next = { x: at.x + (target.x - at.x) * part, y: at.y + (target.y - at.y) * part };
        const arrived = Math.hypot(target.x - next.x, target.y - next.y) < ARRIVED;
        put(id, arrived ? target : next);
        moving ||= !arrived;
      }
      frame = moving ? requestAnimationFrame(step) : 0;
    };
    const follow = (
      hands: Record<string, PlayerHand>,
      before: Record<string, PlayerHand> | null,
    ) => {
      const reduced = prefersReducedMotion();
      for (const id of places.keys()) if (!hands[id]) places.delete(id);
      for (const [id, hand] of Object.entries(hands)) {
        if (before && before[id]?.pointer === hand.pointer) continue;
        const target = toBoardPoint(hand.pointer, geometry);
        if (!target) continue;
        // A hand that was not visible appears where it is instead of flying in.
        if (reduced || !before?.[id] || before[id].idle || !places.has(id)) put(id, target);
        else if (!frame) {
          lastTime = performance.now();
          frame = requestAnimationFrame(step);
        }
      }
    };

    follow(usePresenceStore.getState().hands, null);
    const unsubscribe = usePresenceStore.subscribe((s, previous) => {
      if (s.hands !== previous.hands) follow(s.hands, previous.hands);
    });
    return () => {
      unsubscribe();
      cancelAnimationFrame(frame);
    };
  }, [geometry, shown, nodes, places]);

  useEffect(() => () => places.clear(), [places]);
  return nodes;
}

function Hand({
  player,
  color,
  ref,
}: {
  player: PlayerData;
  color: string;
  ref: Ref<HTMLDivElement>;
}) {
  const held = usePresenceStore((s) => s.hands[player.discordId]?.held);
  const idle = usePresenceStore((s) => s.hands[player.discordId]?.idle === true);
  const leaving = usePresenceStore((s) => s.hands[player.discordId]?.leaving === true);
  const name = getTableName(player);
  const holding = held !== undefined && held.length > 0;
  const Icon = holding ? IconHandGrab : IconHandStop;
  const style = {
    "--hand-color": getPrimaryColorCSS(color),
    "--hand-ink": getTextColor(color),
  } as CSSProperties;
  return (
    <div ref={ref} className={styles.anchor} role="group" aria-label={`${name}'s hand`}>
      <div
        className={styles.hand}
        style={style}
        data-idle={idle || undefined}
        data-leaving={leaving || undefined}
      >
        {holding && (
          <div className={styles.pieces}>
            <HeldPieces pieces={held} faction={player.faction} colorAlias={getColorAlias(color)} />
          </div>
        )}
        <div className={styles.palm} data-holding={holding || undefined}>
          <Icon size={40} className={styles.icon} aria-hidden="true" />
          <span className={styles.name}>{name}</span>
        </div>
      </div>
    </div>
  );
}
