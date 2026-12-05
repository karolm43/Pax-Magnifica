// Small corner mark on cards whose PAX version differs from the official card.
// Plain text "PAX" placeholder today; T-0081 swaps it for the DLC icon and the corner
// placement. Nothing renders in an official game (no variant entries) or for a card
// kept official (choice O in assets/config/pax.json).
import {
  variantEntry,
  type VariantCategory,
} from "@/entities/lookup/variantData";
import styles from "./PaxCardMark.module.css";

type Props = {
  /** Variant-data component category (same keys as `/variant-data` entries). */
  category: VariantCategory;
  /** Component id (front `alias`). */
  id: string;
  className?: string;
};

export function PaxCardMark({ category, id, className }: Props) {
  const entry = variantEntry(category, id);
  if (!entry) return null;
  // T-0078 adds `pax_status` to the backend entry; until then the field is optional
  // and a missing value means "effect not classified", so no marker is shown.
  const textOnly = entry.pax_status === "text-only";
  const label = textOnly ? "PAX card, not automated yet" : "PAX card";
  return (
    <span
      className={className ? `${styles.mark} ${className}` : styles.mark}
      title={label}
      aria-label={label}
    >
      PAX
      {textOnly && <span className={styles.note}> · not automated</span>}
    </span>
  );
}
