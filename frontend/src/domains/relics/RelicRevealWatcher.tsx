import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useParams } from "react-router-dom";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useGameData } from "@/state/useGameContext";
import { usePlayerLook } from "@/domains/invasion/invasionUi";
import { useDiceGate } from "@/domains/dice/diceGate";
import { getPlanetData } from "@/entities/lookup/planets";
import { getExploration } from "@/entities/lookup/explorations";
import type { RelicReveal } from "@/entities/data/types";
import { useHeroFx } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import { playUi } from "@/shared/audio/uiSounds";
import { RelicRevealScene } from "./RelicRevealScene";

/** Scena znika sama po tym czasie, gdy nikt nie kliknie OK. */
const AUTO_CLOSE_MS = 16000;
/** Feed Activity (scena bohatera) może dojść chwilę po stanie gry - tyle czekamy na moment. */
const MOMENT_GRACE_MS = 1200;

/**
 * Odsłonięcie reliktu u WSZYSTKICH graczy (RULES.md 59.8): silnik zapisuje każde dobranie
 * z talii reliktów w ``gameState.relicReveal`` (``core.relics.record_reveal``), a ten
 * komponent odtwarza scenę (fragmenty / The Fracture / eksploracja). Odsłonięcie, które już
 * było w stanie przy otwarciu strony, nie jest odtwarzane. Montowany raz na stronie gry.
 */
export function RelicRevealWatcher() {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const gameData = useGameData();
  const look = usePlayerLook();
  const reveal = gameState?.relicReveal ?? null;
  const seq = reveal?.seq ?? 0;
  const seen = useRef<number | undefined>(undefined);
  const [shown, setShown] = useState<RelicReveal | null>(null);
  // Nowe odsłonięcie czeka na scenę kluczowego momentu z tego samego zagrania (np. bohater
  // Naaz-Rokha: najpierw animacja bohatera, potem relikt).
  const [pending, setPending] = useState<RelicReveal | null>(null);
  const [graceOver, setGraceOver] = useState(false);
  const stageBusy = useHeroFx((s) => s.stageBusy);

  useEffect(() => {
    if (gameState === undefined) return;
    if (seen.current === undefined) {
      seen.current = seq; // pierwszy odczyt: stare odsłonięcie nie jest nowością
      return;
    }
    if (!reveal || seq <= seen.current) {
      // Licznik spadł (nowa gra, Undo): nowy punkt odniesienia.
      seen.current = seq;
      return;
    }
    seen.current = seq;
    setPending(reveal);
    setGraceOver(false);
  }, [gameState, reveal, seq]);

  useEffect(() => {
    if (!pending) return;
    const timer = window.setTimeout(() => setGraceOver(true), MOMENT_GRACE_MS);
    return () => window.clearTimeout(timer);
  }, [pending]);

  useEffect(() => {
    // Moment już gra - czekamy na jego koniec bez względu na okres karencji.
    if (!pending || stageBusy || !graceOver) return;
    setShown(pending);
    setPending(null);
  }, [pending, stageBusy, graceOver]);

  // Plain notices wait until this scene is over.
  const running = pending !== null || shown !== null;
  useEffect(() => {
    useDiceGate.setState({ relic: running });
    return () => useDiceGate.setState({ relic: false });
  }, [running]);

  useEffect(() => {
    if (!shown) return;
    playUi("tech");
    const timer = window.setTimeout(
      () => setShown((s) => (s?.seq === shown.seq ? null : s)),
      AUTO_CLOSE_MS,
    );
    return () => window.clearTimeout(timer);
  }, [shown]);
  useEscapeLayer(ESCAPE_PRIORITY.takeover, () => setShown(null), shown !== null);

  if (!shown) return null;
  const faction =
    gameData?.playerData?.find((p) => p.discordId === shown.playerId)?.faction ??
    shown.playerId;
  const who = look(faction);
  return createPortal(
    <RelicRevealScene
      key={shown.seq}
      reveal={shown}
      who={who.name}
      rgb={who.rgb}
      names={{
        planet: shown.planet ? getPlanetData(shown.planet)?.name : undefined,
        card: shown.card ? getExploration(shown.card)?.name : undefined,
      }}
      onClose={() => setShown(null)}
    />,
    document.body,
  );
}
