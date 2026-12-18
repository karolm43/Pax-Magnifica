/*
 * The components library as a modal window (T-0480): the AppModal shell around
 * `ComponentsLibraryBody`, the same body that renders as the `/library` page.
 * No production surface mounts it today (the main menu routes to `/library`);
 * it is kept — and covered by `ComponentsLibrary.test.tsx` — as the modal
 * presentation of the library for any in-game host that needs it. Mounted
 * only while open (see the body docs), so a closed window never runs the
 * body's PAX hook.
 */
import { AppModal } from "@/shared/ui/AppModal";
import { ComponentsLibraryBody, type SectionId } from "./ComponentsLibraryBody";

export type { SectionId };

type Props = {
  opened: boolean;
  onClose: () => void;
  /** Section preselected at open, e.g. `"relic"`. */
  initialSection?: string | null;
  /** Selection preselected at open (a faction id in the factions section). */
  initialId?: string | null;
};

/** Okno biblioteki komponentów: nawigacja sekcji po lewej, treść po prawej. */
export function ComponentsLibrary({ opened, onClose, initialSection, initialId }: Props) {
  if (!opened) return null;
  return (
    <AppModal
      opened
      onClose={onClose}
      title="Components"
      size="min(1360px, calc(96vw / var(--ui-scale)))"
      centered
    >
      <ComponentsLibraryBody
        initialSection={initialSection}
        initialId={initialId}
        onClose={onClose}
      />
    </AppModal>
  );
}
