/**
 * PAX mark next to a heading whose body comes from the PAX 1.0 rulings (T-0188).
 *
 * A section cites its card (`src: card relics/absol_dominusorb`), so the heading gets
 * the same card mark as a card title (`PaxCardMark`: the PAX icon on the gold disc).
 * A general or mechanic section cites no card (or names one PAX kept official, which
 * has no variant entry) — there the icon alone marks the heading, no new artwork.
 */

import { PaxIcon } from "@/ds";
import {
  variantEntry,
  type VariantCategory,
} from "@/entities/lookup/variantData";
import type { PaxHeading } from "@/domains/rules/types";
import { PaxCardMark } from "@/shared/ui/PaxCardMark";

/** Label of the icon-only mark — the same wording as `PaxCardMark`. */
const PAX_HEADING_LABEL = "PAX 1.0 ruling";

export type PaxHeadingMarkProps = {
  /** Heading as returned by the backend (`pax_headings`). */
  mark: PaxHeading;
};

/** Renders the PAX mark for one heading (card mark when the card is known). */
export function PaxHeadingMark({ mark }: PaxHeadingMarkProps) {
  const category = mark.category as VariantCategory | null;
  if (category !== null && mark.id !== null && variantEntry(category, mark.id)) {
    return <PaxCardMark category={category} id={mark.id} />;
  }
  return (
    <span
      role="img"
      aria-label={PAX_HEADING_LABEL}
      title={PAX_HEADING_LABEL}
      style={{
        display: "inline-block",
        marginInlineStart: "0.4em",
        verticalAlign: "-2px",
        color: "rgb(var(--ds-sig-relic))",
      }}
    >
      <PaxIcon size={14} />
    </span>
  );
}
