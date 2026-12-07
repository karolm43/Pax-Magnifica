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

type MarkSpanProps = {
  label: string;
  textOnly?: boolean;
  corner?: boolean;
  className?: string;
};

/** The gold disc itself — shared by the card mark and the variant-independent seal. */
function MarkSpan({ label, textOnly, corner, className }: MarkSpanProps) {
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

export function PaxCardMark({ category, id, corner, className }: Props) {
  const entry = variantEntry(category, id);
  if (!entry) return null;
  // A missing `pax_status` means "effect not classified": the plain mark, no note.
  // `partial` is treated like `text-only`: the card still has a clause nobody automated yet.
  const textOnly = entry.pax_status === "text-only" || entry.pax_status === "partial";
  const label = textOnly ? PAX_MARK_TEXT_ONLY_LABEL : PAX_MARK_LABEL;
  return <MarkSpan label={label} textOnly={textOnly} corner={corner} className={className} />;
}

export type PaxSealProps = {
  /** Accessible name of the seal (the caller knows what it marks). */
  label: string;
  className?: string;
};

/**
 * The plain gold seal (T-0195): the same mark as `PaxCardMark`, without a variant-data
 * lookup. Surfaces that already know the thing is PAX — a PAX rulings heading, a PAX-only
 * topic in the Rules index — use it, so the mark never degrades to a bare icon.
 */
export function PaxSeal({ label, className }: PaxSealProps) {
  return <MarkSpan label={label} className={className} />;
}
