import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useNavigate, useParams } from "react-router-dom";
import { Button, getPortalRoot, Switch } from "@/ds";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds/escapeLayer";
import {
  IconArrowBackUp,
  IconArrowForwardUp,
  IconArrowsExchange,
  IconDots,
  IconBook2,
  IconUserEdit,
} from "@tabler/icons-react";
import { useGameState } from "@/api/useGameState";
import { DEFAULT_GAME_ID } from "@/config";
import { useAppStore } from "@/state/appStore";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { PlayerEditorModal } from "@/domains/player/components/PlayerEditorModal";
import { BugReportButton } from "@/domains/bug-report/BugReportButton";
import { InvitesButton } from "@/domains/network/NetworkPanel";
import { HostSeatSwitch } from "@/domains/network/WhoAmIBadge";
import hud from "./hudChrome.module.css";
import styles from "./HeaderGameControls.module.css";

/**
 * Nagłówek gry: Zasady, zgłoszenie błędu i — tylko dla hosta — menu God-Mode.
 *
 * God-Mode (RULES.md 44.1a, `HostOnly`) zbiera narzędzia operatora: Undo/Redo historii,
 * swobodny ruch jednostek, edytor graczy i wyłączenie limitu ręki kart akcji (RULES.md 53.8).
 * Gracze cofają własny ruch przyciskiem „Undo last move" w kroku ruchu (`/tactical/undo-move`).
 * Stan przychodzi przez WebSocket, więc ręczne odświeżanie nie jest potrzebne.
 */
export function HeaderGameControls() {
  const navigate = useNavigate();
  const params = useParams<{ mapid: string }>();
  const { data: me } = useNetworkMe();
  const isHost = !me?.network || me.host;
  // Gra, której dotyczy przeglądarka Zasad — ta sama, którą pokazuje widok planszy.
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const moveMode = useAppStore((s) => s.moveMode);
  const moveFrom = useAppStore((s) => s.moveFrom);
  const close = () => {
    setOpen(false);
    trigger.current?.focus();
  };
  useEscapeLayer(ESCAPE_PRIORITY.transient, close, open);
  useEffect(() => {
    if (!open) return;
    panel.current?.querySelector("button")?.focus();
    const outside = (event: Event) => {
      const target = event.target as Node;
      if (
        !panel.current?.contains(target) &&
        !trigger.current?.contains(target)
      )
        setOpen(false);
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
    };
  }, [open]);

  return (
    <>
      <Button
        ref={trigger}
        className={hud.hudButton}
        variant="default"
        size="xs"
        aria-expanded={open}
        data-header-disclosure=""
        aria-controls="game-tools"
        onClick={() => setOpen(!open)}
        leftSection={<IconDots size={16} aria-hidden />}
      >
        {isHost && moveMode
          ? moveFrom
            ? "Pick destination…"
            : "Pick source…"
          : "More"}
      </Button>
      {/* Keep the modal owners mounted even when the tools panel closes. */}
      {createPortal(
        <div
          id="game-tools"
          ref={panel}
          className={styles.menu}
          hidden={!open}
          role="group"
          aria-label="Game tools"
        >
          <div
            className={styles.tools}
            onClick={(event) => {
              if (
                event.target instanceof Element &&
                event.target.closest("button")
              )
                close();
            }}
          >
            <InvitesButton className={hud.hudButton} />
            {/* Przeglądarka Zasad TI4; `from=game` daje w niej powrót „Wróć do gry", a `game`
          — zbiór treści gry (PAX 1.0 czyta własne rulingi; T-0188). */}
            <Button
              variant="default"
              size="xs"
              className={hud.hudButton}
              leftSection={<IconBook2 size={14} />}
              onClick={() =>
                navigate(`/rules?from=game&game=${encodeURIComponent(gameId)}`)
              }
              title="Open the Rules browser"
            >
              Rules
            </Button>
            {/* Zgłoszenie błędu: zrzut widoku + opis → bug_reports/ na dysku hosta. */}
            <BugReportButton />
            {isHost && <HostSeatSwitch />}
          </div>
          {isHost && <GodModeMenu onClose={close} />}
        </div>,
        getPortalRoot() ?? document.body,
      )}
    </>
  );
}

function GodModeMenu({ onClose }: { onClose: () => void }) {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const { undo, redo, setActionCardLimitDisabled } = useBoardEditor();
  const moveMode = useAppStore((s) => s.moveMode);
  const toggleMoveMode = useAppStore((s) => s.toggleMoveMode);
  const [busy, setBusy] = useState(false);
  const [playerEditorOpen, setPlayerEditorOpen] = useState(false);
  const limitDisabled = gameState?.actionCardLimitDisabled === true;

  const run = async (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PlayerEditorModal
        opened={playerEditorOpen}
        onClose={() => setPlayerEditorOpen(false)}
      />
      <div role="menu" aria-label="God Mode">
        <span className={styles.heading}>God Mode · host only</span>
        <div className={styles.row}>
          <button
            type="button"
            role="menuitem"
            className={styles.item}
            disabled={busy}
            onClick={() => void run(undo)}
            title="Revert the most recent change in the game history"
          >
            <IconArrowBackUp size={14} aria-hidden="true" /> Undo
          </button>
          <button
            type="button"
            role="menuitem"
            className={styles.item}
            disabled={busy}
            onClick={() => void run(redo)}
            title="Re-apply the change that was undone"
          >
            <IconArrowForwardUp size={14} aria-hidden="true" /> Redo
          </button>
        </div>
        <button
          type="button"
          role="menuitem"
          className={styles.item}
          data-active={moveMode || undefined}
          onClick={() => {
            toggleMoveMode();
            onClose();
          }}
          title="Move units freely: click the source system, then the destination"
        >
          <IconArrowsExchange size={14} aria-hidden="true" />
          {moveMode ? "Stop moving units" : "Move units (no rules)"}
        </button>
        <button
          type="button"
          role="menuitem"
          className={styles.item}
          onClick={() => {
            setPlayerEditorOpen(true);
            onClose();
          }}
          title="Edit player data"
        >
          <IconUserEdit size={14} aria-hidden="true" /> Edit players
        </button>
        <div className={styles.switchRow}>
          <Switch
            size="sm"
            label="No action card hand limit"
            checked={limitDisabled}
            disabled={busy}
            onChange={(event) => {
              const checked = event.currentTarget.checked;
              void run(() => setActionCardLimitDisabled(checked));
            }}
          />
        </div>
      </div>
    </>
  );
}
