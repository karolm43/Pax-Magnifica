import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useNavigate, useParams } from "react-router-dom";
import {
  IconArrowBackUp, IconArrowForwardUp, IconArrowsExchange, IconBook2, IconEyeOff, IconFeather, IconHash, IconHelpCircle, IconHistory,
  IconKeyboard, IconMenu2, IconMessageCircle, IconPlayerSkipForward, IconPlayerTrackNext, IconRoute, IconSettings, IconSticker, IconUserEdit,
  IconVolume, type Icon,
} from "@tabler/icons-react";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useGameState } from "@/api/useGameState";
import { DEFAULT_GAME_ID } from "@/config";
import { BugReportButton } from "@/domains/bug-report/BugReportButton";
import { useChronicleStore } from "@/domains/chronicle";
import { ThemeSwatches } from "@/domains/game-shell/components/TabsControls/ThemeSwatches";
import { toggleCleanView } from "@/domains/navigation/cleanView";
import { useMainTabStore } from "@/domains/navigation/mainTabStore";
import { LiveBadge } from "@/domains/network/LiveBadge";
import { InvitesButton } from "@/domains/network/NetworkPanel";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { HostSeatSwitch, WhoAmIBadge } from "@/domains/network/WhoAmIBadge";
import { PlayerEditorModal } from "@/domains/player/components/PlayerEditorModal";
import { useTutorialStore } from "@/domains/tutorial";
import { TUTORIAL_TARGETS, tutorialTarget, type TutorialTargetId } from "@/domains/tutorial/targets";
import { getPortalRoot, Switch } from "@/ds";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds/escapeLayer";
import { isPaxGame } from "@/entities/data/officialSources";
import { AudioSettingsPanel } from "@/shared/audio/AudioSettingsPanel";
import { PaxBadge } from "@/shared/ui/PaxBadge";
import { useAppStore, useSettingsStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import { OpenGames } from "./OpenGames";
import { Tip } from "./Tip";
import styles from "./ScreenMenu.module.css";

const showMap = () => useMainTabStore.getState().open("map");

/** The whole turn log (rounds, search, export), over the page the player is on. */
export const showFullLog = () => useAppStore.getState().setActivityPanelOpen(true);

type ItemProps = { icon: Icon; label: string; press: () => void; hotkey?: string; target?: TutorialTargetId; "data-sound"?: "none" };
const Item = ({ icon: Glyph, label, press, hotkey, target, "data-sound": sound }: ItemProps) => (
  <button type="button" data-close data-sound={sound} {...(target ? tutorialTarget(target) : {})} onClick={press}>
    <Glyph size={19} stroke={1.6} aria-hidden="true" />{label}{hotkey && <kbd>{hotkey}</kbd>}
  </button>
);

/** Everything the old header rows offered beside the board (user decisions 20 and 22). */
export function ScreenMenu() {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const gameId = useParams<{ mapid: string }>().mapid ?? DEFAULT_GAME_ID;
  const handlers = useSettingsStore((s) => s.handlers);
  const openGuide = useTutorialStore((s) => s.openGuide);
  const navigate = useNavigate();
  const game = useGameData();
  const { data: me } = useNetworkMe();
  const host = !me?.network || me.host;
  const moving = useAppStore((s) => s.moveMode);
  const movingFrom = useAppStore((s) => s.moveFrom);
  useEscapeLayer(ESCAPE_PRIORITY.transient, () => { setOpen(false); trigger.current?.focus(); }, open);
  useEffect(() => {
    if (!open) return;
    box.current?.querySelector("button")?.focus();
    const outside = (event: Event) => {
      const target = event.target as Node;
      if (!box.current?.contains(target) && !trigger.current?.contains(target)) setOpen(false);
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
    };
  }, [open]);
  const links = [[game?.actionsJumpLink, "actions"], [game?.tableTalkJumpLink, "table-talk"]].filter(([href]) => href);

  return (
    <>
      <button ref={trigger} type="button" className={styles.trigger} aria-label="Menu" aria-expanded={open} aria-controls="screen-menu" data-header-disclosure onClick={() => setOpen(!open)} {...tutorialTarget(TUTORIAL_TARGETS.menu)}>
        <IconMenu2 size={23} stroke={1.7} aria-hidden="true" />
        {host && moving ? <span className={styles.moving}>{movingFrom ? "Pick destination" : "Pick source"}</span> : <Tip>Menu</Tip>}
      </button>
      {/* Hidden, not unmounted: the bug report, the invitations and the player editor keep their own windows. */}
      {createPortal(
        <div id="screen-menu" ref={box} className={styles.menu} role="group" aria-label="Menu" hidden={!open} data-chrome
          onClick={(e) => { if ((e.target as Element).closest("[data-close], [data-close-all] button")) setOpen(false); }}>
          <header><WhoAmIBadge /><PaxBadge pax={isPaxGame(game?.cardPool)} /><LiveBadge /></header>
          <OpenGames gameId={gameId} />
          <div className={styles.items}>
            <Item icon={IconSettings} label="Settings" press={() => handlers.setSettingsModalOpened(true)} target={TUTORIAL_TARGETS.settings} />
            <Item icon={IconMessageCircle} label="Chat" hotkey="C" press={() => useAppStore.getState().setChatOpen(true)} target={TUTORIAL_TARGETS.chat} />
            <Item icon={IconKeyboard} label="Keyboard shortcuts" press={() => handlers.setKeyboardShortcutsModalOpened(true)} />
            <Item icon={IconHistory} label="Full log" hotkey="L" press={showFullLog} />
            <Item icon={IconHelpCircle} label="How to play" press={() => openGuide()} target={TUTORIAL_TARGETS.guide} />
            <Item icon={IconFeather} label="Chronicle" press={() => { showMap(); useChronicleStore.getState().setOpen(true); }} target={TUTORIAL_TARGETS.chronicle} />
            <Item icon={IconRoute} label="Tour of the screen" press={() => openGuide("tour")} />
            <Item icon={IconEyeOff} label="Clean view" hotkey="H" press={() => { showMap(); toggleCleanView(); }} />
            <Item icon={IconBook2} label="Rules" press={() => navigate(`/rules?from=game&game=${encodeURIComponent(gameId)}`)} />
            <Item icon={IconSticker} label="Unit decals" press={() => { showMap(); window.dispatchEvent(new CustomEvent("toggleTryDecals")); }} />
            {links.map(([href, label]) => (
              <a key={label} href={href ?? undefined} target="_blank" rel="noopener noreferrer"><IconHash size={19} stroke={1.6} aria-hidden="true" />{label}</a>
            ))}
          </div>
          <div className={styles.own} data-close-all><BugReportButton /><InvitesButton />{host && <HostSeatSwitch />}</div>
          <details>
            <summary><IconVolume size={19} stroke={1.6} aria-hidden="true" /> Sound</summary>
            <AudioSettingsPanel />
          </details>
          <div className={styles.themes}><span>Theme</span><ThemeSwatches /></div>
          {host && <HostTools gameId={gameId} moving={moving} />}
        </div>,
        getPortalRoot() ?? document.body,
      )}
    </>
  );
}

/** God-Mode of the host (RULES.md 44.1a); the skips only with Settings -> Testing on. */
function HostTools({ gameId, moving }: { gameId: string; moving: boolean }) {
  const { undo, redo, setActionCardLimitDisabled, skipPhase, skipPlayer, nextPlayer, closeWindow } = useBoardEditor();
  const { data: state } = useGameState(gameId);
  const toggleMoveMode = useAppStore((s) => s.toggleMoveMode);
  const testing = useSettingsStore((s) => s.settings.skipPhases);
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const run = (fn: () => Promise<void>) => () => {
    if (busy) return;
    setBusy(true);
    void fn().finally(() => setBusy(false));
  };
  const phase = state?.phase ?? "";
  const extra: ReactNode = testing && (
    <>
      <Item icon={IconPlayerTrackNext} label="Skip phase" press={run(skipPhase)} data-sound="none" />
      {phase === "action" && <Item icon={IconPlayerSkipForward} label="Skip player" press={run(skipPlayer)} />}
      {phase.startsWith("agenda") && !state?.agendaPhase && <Item icon={IconPlayerSkipForward} label="Next player" press={run(() => nextPlayer())} />}
      {state?.pendingWindow && <Item icon={IconPlayerSkipForward} label="Close window" press={run(() => closeWindow())} />}
    </>
  );
  return (
    <section aria-label="Host tools">
      <h3>Host</h3>
      <div className={styles.items}>
        <Item icon={IconArrowBackUp} label="Undo" press={run(undo)} />
        <Item icon={IconArrowForwardUp} label="Redo" press={run(redo)} />
        <Item icon={IconArrowsExchange} label={moving ? "Stop moving units" : "Move units freely"} press={toggleMoveMode} />
        <Item icon={IconUserEdit} label="Edit players" press={() => setEditing(true)} />
        {extra}
      </div>
      <Switch size="sm" label="No action card hand limit" checked={state?.actionCardLimitDisabled === true} disabled={busy}
        onChange={(e) => { const on = e.currentTarget.checked; run(() => setActionCardLimitDisabled(on))(); }} />
      <PlayerEditorModal opened={editing} onClose={() => setEditing(false)} />
    </section>
  );
}
