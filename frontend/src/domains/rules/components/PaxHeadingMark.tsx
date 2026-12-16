/**
 * PAX mark next to a heading whose body comes from the PAX 1.0 rulings (T-0188, T-0195).
 *
 * The same gold seal as a card title (`PaxCardMark`) — never a bare icon and never
 * dependent on the variant payload: the heading is marked because its rulings are ours,
 * not because the section names a card whose PAX version happens to be loaded.
 */

import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { PaxSeal } from "@/shared/ui/PaxCardMark";

/** Label of the seal next to a heading. */
const PAX_HEADING_LABEL = `${PAX_VERSION_LABEL} ruling`;

/** Renders the PAX seal for one heading taken from the PAX rulings. */
export function PaxHeadingMark() {
  return <PaxSeal label={PAX_HEADING_LABEL} />;
}
