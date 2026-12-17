import { Fragment, useContext, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Modal, Button, MoreBelowAnchor } from "@/ds";
import { IconAlertTriangle, IconCompass, IconFileText, IconBook, IconBolt } from "@tabler/icons-react";
import { QueryClientContext } from "@tanstack/react-query";
import { useFactionBriefing, type BriefingItem } from "@/api/useFactionBriefing";
import { useFaction } from "@/api/useNewGame";
import { FactionSummary } from "@/domains/setup/FactionSummary";
import { useFactionAccent } from "@/domains/setup/FactionBackdrop";
import { FactionThumb } from "@/domains/setup/room/FactionThumb";
import { useBriefingStore } from "./briefingStore";
import { useBriefingAutoOpen } from "./useBriefingAutoOpen";
import styles from "./FactionBriefing.module.css";

const sectionIcons: Record<string, typeof IconCompass> = {
  how_you_play: IconCompass,
  your_edge: IconBolt,
  rules_to_remember: IconBook,
  watch_out: IconAlertTriangle,
};

/** Renders inline `*italics*` as `<em>`; no markdown library for that one case. */
export function renderBriefingText(text: string): ReactNode {
  const parts = text.split(/(\*[^*\n]+\*)/g);
  if (parts.length === 1) return text;
  return parts.map((part, index) => {
    const match = part.match(/^\*([^*\n]+)\*$/);
    return match ? (
      <em key={index}>{match[1]}</em>
    ) : (
      <Fragment key={index}>{part}</Fragment>
    );
  });
}

function SourceTag({ item }: { item: BriefingItem }) {
  if (!item.source_file || !item.source_heading) return null;
  return (
    <span className={styles.source}>
      Ruling · {item.source_heading}
    </span>
  );
}

export interface FactionBriefingProps {
  factionId: string;
  onClose: () => void;
  /** Controlled open state so closing can return focus to the opener before unmount. */
  opened?: boolean;
}

/**
 * The faction briefing window: written sections + the faction's components from data.
 * Built on the ds `Modal` (focus trap, focus return to the opener, Esc and backdrop).
 */
export function FactionBriefing({ factionId, onClose, opened = true }: FactionBriefingProps) {
  const { data: briefing } = useFactionBriefing(factionId);
  const { data: faction } = useFaction(factionId);
  const accent = useFactionAccent(factionId);

  useEffect(() => {
    if (briefing === null) onClose();
  }, [briefing, onClose]);

  if (!briefing) return null;

  const factionName = faction?.name ?? briefing.title;

  return (
    <Modal
      opened={opened}
      onClose={onClose}
      title={
        <>
          <span className={styles.art} aria-hidden="true">
            {faction && (
              <FactionThumb faction={faction} imgClassName={styles.portrait}
                symbolClassName={styles.crest} symbolSize={48} />
            )}
          </span>
          <span>
            <span className={styles.kicker} aria-hidden="true">Faction briefing</span>
            {factionName}
          </span>
        </>
      }
      styles={{
        content: { "--brief-accent": accent } as CSSProperties,
        header: { padding: 0 },
        body: { padding: 0 },
      }}
      size="min(1100px, 100%)"
      zIndex="var(--z-faction-briefing)"
      withCloseButton={false}
      classNames={{
        overlay: styles.overlay,
        inner: styles.inner,
        content: styles.window,
        header: styles.header,
        title: styles.title,
        body: styles.body,
      }}
      footer={
        <div className={styles.actions}>
          <Button variant="primary" size="md" onClick={onClose}>
            Close
          </Button>
        </div>
      }
    >
      <div className={styles.content}>
        <p className={styles.tagline}>{briefing.tagline}</p>

        {briefing.sections.map((section) => {
          const headingId = `briefing-section-${factionId}-${section.key}`;
          const Icon = sectionIcons[section.key] ?? IconFileText;
          return (
            <section
              key={section.key}
              className={styles.section}
              data-section={section.key}
              aria-labelledby={headingId}
            >
              <h3 id={headingId} className={styles.sectionHeading}>
                <Icon size={20} stroke={1.7} aria-hidden="true" />
                {section.heading}
              </h3>
              <ul className={styles.list}>
                {section.items.map((item, index) => (
                  <li key={index} className={styles.item}>
                    <span>{renderBriefingText(item.text)}</span>
                    <SourceTag item={item} />
                  </li>
                ))}
              </ul>
            </section>
          );
        })}

        {faction && (
          <section className={styles.summary} aria-label="Faction components">
            <h3 className={styles.divider}>Faction components</h3>
            <FactionSummary faction={faction} />
          </section>
        )}
      </div>
      <MoreBelowAnchor className={styles.cue} />
    </Modal>
  );
}

/**
 * Mount point for the in-game briefing: auto-opens after the intro and renders the
 * window requested from the faction sheet. One line in `GameMapPage`.
 */
export function FactionBriefingAutoOpen({ gameId = "local" }: { gameId?: string }) {
  const openFactionId = useBriefingStore((state) => state.openFactionId);
  const closeBriefing = useBriefingStore((state) => state.closeBriefing);
  const lastGameId = useRef(gameId);
  const initialResetDone = useRef(false);
  const mountedRef = useRef(false);
  // Keep the window mounted through the close transition so ds Modal returns focus.
  const [shownFactionId, setShownFactionId] = useState<string | null>(null);
  const [modalOpened, setModalOpened] = useState(false);

  // Clear any stale open window when a new mount/game takes over (before auto-open runs).
  useEffect(() => {
    if (!initialResetDone.current) {
      initialResetDone.current = true;
      closeBriefing();
    }
    if (lastGameId.current !== gameId) {
      lastGameId.current = gameId;
      closeBriefing();
    }
  }, [gameId, closeBriefing]);

  // Unmount of the mount point: close the store, but let StrictMode's quick remount win.
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      queueMicrotask(() => {
        if (!mountedRef.current) closeBriefing();
      });
    };
  }, [closeBriefing]);

  useEffect(() => {
    if (openFactionId) setShownFactionId(openFactionId);
  }, [openFactionId]);

  // Mount closed first, then flip open on the next commit so the ds Modal captures the opener.
  useEffect(() => {
    if (!openFactionId) {
      setModalOpened(false);
      return;
    }
    if (shownFactionId === openFactionId) setModalOpened(true);
  }, [openFactionId, shownFactionId]);

  useBriefingAutoOpen();

  if (!shownFactionId) return null;
  return (
    <FactionBriefing
      factionId={shownFactionId}
      opened={modalOpened && openFactionId === shownFactionId}
      onClose={closeBriefing}
    />
  );
}

/** Sheet button: hidden while the faction has no briefing (404) or no query provider. */
export function FactionBriefingButton({ faction }: { faction: string }) {
  const client = useContext(QueryClientContext);
  if (!client) return null;
  return <FactionBriefingButtonWithClient faction={faction} />;
}

function FactionBriefingButtonWithClient({ faction }: { faction: string }) {
  const { data: briefing } = useFactionBriefing(faction || null);
  const openBriefing = useBriefingStore((state) => state.openBriefing);
  if (!briefing) return null;
  return (
    <Button
      variant="subtle"
      size="xs"
      leftSection={<IconFileText size={14} aria-hidden="true" />}
      onClick={() => openBriefing(faction)}
    >
      Briefing
    </Button>
  );
}
