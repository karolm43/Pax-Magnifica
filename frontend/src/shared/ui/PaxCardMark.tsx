// The PAX mark on a card face whose PAX version differs from the official card (T-0081):
// the PAX icon on a small gold disc. A text-only card (effect not automated yet) gets a
// dashed ring and a dot. Nothing renders in an official game (no variant entries) or for
// a card kept official (choice O in assets/config/pax.json).
//
// `corner` pins the mark to the top-right corner of the card; the card must be
// `position: relative`. Without it the mark sits inline (next to a title).
import { PaxIcon } from "@/ds";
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
  /** Pin to the top-right corner of a `position: relative` card. */
  corner?: boolean;
  className?: string;
};

const PAX_MARK_LABEL = "Changed by PAX";
const PAX_MARK_TEXT_ONLY_LABEL = "Changed by PAX, not automated yet";

export function PaxCardMark({ category, id, corner, className }: Props) {
  const entry = variantEntry(category, id);
  if (!entry) return null;
  // A missing `pax_status` means "effect not classified": the plain mark, no note.
  // `partial` is treated like `text-only`: the card still has a clause nobody automated yet.
  const textOnly = entry.pax_status === "text-only" || entry.pax_status === "partial";
  const label = textOnly ? PAX_MARK_TEXT_ONLY_LABEL : PAX_MARK_LABEL;
  const classes = [styles.mark, corner && styles.corner, className].filter(Boolean).join(" ");
  return (
    <span
      className={classes}
      role="img"
      title={label}
      aria-label={label}
      data-text-only={textOnly || undefined}
    >
      {/* The CSS sizes the icon to the disc (T-0183); 18 is only the attribute fallback. */}
      <PaxIcon size={18} />
    </span>
  );
}
