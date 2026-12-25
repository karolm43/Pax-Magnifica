/*
 * The host-only Milty preview (R44.5d, T-0535): the generated slices and
 * faction pool before acceptance. The parent prepared the lobby before the
 * first generate (T-0599: opened unlisted with a reset, draft PUT with
 * `miltySettings`); rerolls go through the stateless
 * `POST /lobby/milty/generate` (nothing is stored, so no guest can see this).
 * Only "Accept and open lobby" hands the proposal to the parent, which
 * accepts the slices and lists the lobby. Once accept is clicked every
 * reroll locks — the draft is fixed from then.
 */
import { useRef, useState } from "react";
import { buttonClass } from "@/ds";
import type { FactionInfo } from "@/api/useNewGame";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import { FactionPreviewModal } from "../preview/FactionPreviewModal";
import {
  type MiltyGenerateRequest,
  type MiltyProposal,
} from "./miltySettings";
import { SliceCard, valueRange } from "./SliceCard";
import { PageFrame } from "@/ds/PageFrame";
import styles from "./MiltyPreview.module.css";

export function MiltyPreview({
  config,
  initialProposal,
  factions,
  pax = false,
  onGenerate,
  onAccept,
  onBack,
}: {
  /** Creator settings the preview was generated with (rerolls echo them). */
  config: MiltyGenerateRequest;
  initialProposal: MiltyProposal;
  /** Every faction available for the read-only preview window. */
  factions: readonly FactionInfo[];
  pax?: boolean;
  onGenerate: (request: MiltyGenerateRequest) => Promise<MiltyProposal>;
  onAccept: (proposal: MiltyProposal) => Promise<void>;
  /** May be async (discard the prepared lobby first, T-0599); fire-and-forget here. */
  onBack: () => void | Promise<void>;
}) {
  const [proposal, setProposal] = useState<MiltyProposal>(initialProposal);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [accepting, setAccepting] = useState(false);
  const [previewFactionId, setPreviewFactionId] = useState<string | null>(null);
  // In-flight guard: a double click (or a StrictMode double event) must not
  // fire the same generate/accept twice.
  const inFlight = useRef(false);
  const locked = busy || accepting;

  const run = async (action: () => Promise<void>) => {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      // A refused generate/reroll changes nothing: the current proposal stays.
      setError(e instanceof Error ? e.message : "The Milty generate failed.");
      throw e;
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  };

  const reroll = (request: MiltyGenerateRequest) =>
    void run(async () => {
      const next = await onGenerate(request);
      setProposal(next);
    }).catch(() => undefined);

  const rerollAll = () =>
    reroll({
      ...config,
      slices: proposal.slices.map((s) => s.tiles),
      factions: proposal.factions,
      reroll: "all",
    });

  const rerollSlice = (index: number) =>
    reroll({
      ...config,
      slices: proposal.slices.map((s) => s.tiles),
      factions: proposal.factions,
      reroll: "slice",
      index,
    });

  const rerollFactions = () =>
    reroll({
      ...config,
      slices: proposal.slices.map((s) => s.tiles),
      factions: proposal.factions,
      reroll: "factions",
    });

  const accept = () => {
    if (inFlight.current || accepting) return;
    setAccepting(true);
    void run(async () => {
      await onAccept(proposal);
    }).catch(() => {
      // The lobby was not opened (or accept refused): preview unlocks again.
      setAccepting(false);
    });
  };

  const factionName = (id: string) => factions.find((f) => f.id === id)?.name ?? id;

  const range = valueRange(proposal.slices);
  return (
    <PageFrame scene className={styles.frame} title="Milty draft preview"
      back={<button type="button" className={styles.back} disabled={locked}
        onClick={() => void onBack()}>Back to the creator</button>}
      actions={<>
        <span className={styles.summary}>{proposal.slices.length} slices · {proposal.factions.length} factions</span>
        <button type="button" className={buttonClass("primary", "lg", styles.accept)}
          disabled={locked} onClick={accept}>
          {accepting ? "Opening lobby…" : "Accept and open lobby"}
        </button>
      </>}>
    <section className={styles.root} aria-label="Milty draft preview">
      <p className={styles.hint}>
        Only you can see this preview. Nothing reaches the lobby until you accept — then the
        slices and factions are fixed.
      </p>

      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

      <section aria-label="Proposed slices">
        <h2 className={styles.sectionTitle}>Slices</h2>
        <div className={styles.sliceGrid}>
          {proposal.slices.map((slice, index) => (
            <SliceCard
              key={index}
              slice={slice}
              range={range}
              index={index}
              disabled={locked}
              onReroll={rerollSlice}
            />
          ))}
        </div>
        <div className={styles.actions}>
          <button
            type="button"
            className={buttonClass("default", "md")}
            disabled={locked}
            onClick={rerollAll}
          >
            Reroll all slices
          </button>
        </div>
      </section>

      <section aria-label="Faction pool">
        <h2 className={styles.sectionTitle}>Factions</h2>
        <div className={styles.factionRow}>
          {proposal.factions.map((factionId) => (
            <button
              key={factionId}
              type="button"
              className={styles.factionChip}
              aria-label={factionName(factionId)}
              onClick={() => setPreviewFactionId(factionId)}
            >
              <CircularFactionIcon faction={factionId} size={28} />
              <span>{factionName(factionId)}</span>
            </button>
          ))}
        </div>
        <div className={styles.actions}>
          <button
            type="button"
            className={buttonClass("default", "md")}
            disabled={locked}
            onClick={rerollFactions}
          >
            Reroll factions
          </button>
        </div>
      </section>

      {previewFactionId !== null && (
        <FactionPreviewModal
          opened
          factionId={previewFactionId}
          order={proposal.factions}
          factions={factions}
          pax={pax}
          onNavigate={setPreviewFactionId}
          onClose={() => setPreviewFactionId(null)}
        />
      )}
    </section>
    </PageFrame>
  );
}
