import { BACKS, HandCard, type CardTab } from "@/domains/game-shell/components/BottomHandDock/HandCard";
import { KnownCards } from "@/domains/game-shell/components/BottomHandDock/KnownCards";
import { usePlayerData } from "@/api/usePlayerData";
import { usePlayerHand } from "@/domains/game-shell/components/SecretHand/usePlayerHand";
import type { PlayerData } from "@/entities/data/types";
import { Piece } from "./Piece";
import styles from "./TablePanels.module.css";

/*
 * The hand on the playmat: the SAME tiles as the hand bar on the map (`HandCard`: back, name, tag,
 * click = full card), laid out by category. Read-only - cards are played by dragging them from the
 * hand bar on the map. Somebody else's hand is a pile of backs with the public card counts.
 */

const GROUPS: { tab: CardTab; label: string }[] = [
  { tab: "actions", label: "Action cards" },
  { tab: "secrets", label: "Secret objectives" },
  { tab: "notes", label: "Promissory notes" },
];

export function HandPanel({ gameId, player, own }: { gameId: string; player: PlayerData; own: boolean }) {
  if (own) return <OwnHand gameId={gameId} player={player} />;
  const counts: Record<CardTab, number> = {
    actions: player.acCount ?? 0,
    secrets: player.soCount ?? 0,
    notes: player.pnCount ?? 0,
    relics: 0,
  };
  return (
    <Piece label="Hand" area="hand" aside={<span className={styles.note}>Hidden cards</span>}>
      <div className={styles.hand}>
        {GROUPS.map(({ tab, label }) => (
          <div key={tab} className={styles.handGroup} role="group" aria-label={`${counts[tab]} ${label.toLowerCase()}`}>
            <span className={styles.label}>{label}</span>
            <span
              className={styles.back}
              data-empty={counts[tab] === 0 || undefined}
              style={counts[tab] > 0 ? { backgroundImage: `url("${BACKS[tab]}")` } : undefined}
            >
              <b>{counts[tab]}</b>
            </span>
          </div>
        ))}
      </div>
    </Piece>
  );
}

/** The desk player's hand - the same endpoint as the hand bar on the map. */
function OwnHand({ gameId, player }: { gameId: string; player: PlayerData }) {
  const { data: hand, isLoading } = usePlayerHand(gameId, {
    ignoreAuthGate: true,
    player: player.discordId ?? null,
  });
  // Knowledge from "look at..." cards: agenda deck order (RULES.md 53.5.a1), revealed secrets, M'aban.
  const { data: mabanPeek } = usePlayerData(gameId, { select: (d) => d.gameState?.peek ?? null });
  const { data: players } = usePlayerData(gameId, { select: (d) => d.playerData ?? [] });
  const frontier = player.frontierCards ?? [];
  const ids: Record<CardTab, string[]> = {
    actions: [...(hand?.actionCards ?? []), ...frontier],
    secrets: hand?.secretObjectives ?? [],
    notes: hand?.promissoryNotes ?? [],
    relics: [],
  };

  const hasKnown =
    (hand?.agendaPeek?.length ?? 0) > 0 ||
    (hand?.agendaPeekBottom?.length ?? 0) > 0 ||
    Object.keys(hand?.revealedSecrets ?? {}).length > 0 ||
    Boolean(mabanPeek);

  return (
    <>
      {hasKnown && (
        <Piece label="What you know" area="known">
          <KnownCards
            agendaTop={hand?.agendaPeek ?? []}
            agendaBottom={hand?.agendaPeekBottom ?? []}
            revealedSecrets={hand?.revealedSecrets ?? {}}
            maban={mabanPeek ?? null}
            players={players ?? []}
          />
        </Piece>
      )}
      <Piece
        label="Hand cards"
        title="Your hand"
        count={GROUPS.reduce((sum, { tab }) => sum + ids[tab].length, 0)}
        area="hand"
        aside={
          <span className={styles.note}>
            Click a card to read it. Play cards from the hand bar on the map.
          </span>
        }
      >
        {isLoading && !hand ? <p className={styles.hint}>Loading hand...</p> : null}
        <div className={styles.hand}>
          {GROUPS.map(({ tab, label }) => (
            <div key={tab} className={styles.handGroup}>
              <span className={styles.label}>
                {label} {ids[tab].length}
              </span>
              {ids[tab].length === 0 ? (
                <span className={styles.back} data-empty aria-hidden="true" />
              ) : (
                <div className={styles.handCards} role="list" aria-label={label}>
                  {ids[tab].map((id, index) => (
                    <div key={`${tab}-${id}-${index}`} role="listitem">
                      <HandCard tab={tab} id={id} frontier={tab === "actions" && frontier.includes(id)} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </Piece>
    </>
  );
}
