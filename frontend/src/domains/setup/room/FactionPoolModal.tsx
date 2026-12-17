/*
 * The host's random faction pool (T-0474): large toggle chips for every
 * playable faction. The pool limits only the Random draw and the draw-two
 * deal; explicit picks are never blocked by it. Applying the full set clears
 * the pool (`null` = all factions).
 */
import { useEffect, useMemo, useState } from "react";
import { buttonClass, Modal, TextInput } from "@/ds";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import type { FactionInfo } from "@/api/useNewGame";
import type { FactionPool } from "./lobbySettings";
import styles from "./FactionPoolModal.module.css";

export function FactionPoolModal({
  opened,
  factions,
  pool,
  onClose,
  onApply,
}: {
  opened: boolean;
  factions: readonly FactionInfo[];
  /** Current pool (`null` = all playable factions). */
  pool: FactionPool;
  onClose: () => void;
  onApply: (pool: FactionPool) => void;
}) {
  const [draft, setDraft] = useState<readonly string[]>([]);
  const [query, setQuery] = useState("");

  // Start from the host's current pool (all factions when it is `null`).
  useEffect(() => {
    if (!opened) return;
    setDraft(pool === null ? factions.map((f) => f.id) : [...pool]);
    setQuery("");
  }, [opened, pool, factions]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return [...factions]
      .sort((a, b) => a.name.localeCompare(b.name))
      .filter(
        (f) => q.length === 0 || f.name.toLowerCase().includes(q) || f.id.toLowerCase().includes(q),
      );
  }, [factions, query]);

  const toggle = (id: string) =>
    setDraft((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));

  const apply = () => {
    onApply(draft.length >= factions.length || draft.length === 0 ? null : [...draft]);
    onClose();
  };

  return (
    <Modal
      opened={opened}
      onClose={onClose}
      title="Random faction pool"
      ariaLabel="Random faction pool"
      size={760}
    >
      <div className={styles.body}>
        <p className={styles.hint}>
          Random factions and the draw-two deal are drawn from this pool. Explicit picks are not
          limited by it. {draft.length} of {factions.length} factions in the pool.
        </p>
        <TextInput
          placeholder="Search factions…"
          value={query}
          onChange={(e) => setQuery(e.currentTarget.value)}
          aria-label="Search factions"
        />
        <div className={styles.grid} role="group" aria-label="Factions in the pool">
          {visible.map((faction) => {
            const inPool = draft.includes(faction.id);
            return (
              <button
                key={faction.id}
                type="button"
                aria-pressed={inPool}
                aria-label={faction.name}
                className={`${styles.chip} ${inPool ? styles.chipOn : ""}`}
                onClick={() => toggle(faction.id)}
              >
                <CircularFactionIcon faction={faction.id} size={28} />
                <span className={styles.chipName}>{faction.name}</span>
              </button>
            );
          })}
        </div>
        <div className={styles.actions}>
          <button
            type="button"
            className={styles.action}
            onClick={() => setDraft(factions.map((f) => f.id))}
          >
            All factions
          </button>
          <button type="button" className={styles.action} onClick={onClose}>
            Cancel
          </button>
          <button type="button" className={buttonClass("primary", "lg")} onClick={apply}>
            Apply faction pool
          </button>
        </div>
      </div>
    </Modal>
  );
}
