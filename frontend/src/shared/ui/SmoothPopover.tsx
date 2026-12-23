import { useContentScale } from "@/shared/ui/ScaledContent";
import { Popover, type PopoverDropdownProps, type PopoverProps } from "@/ds";
import { createContext, useContext, useState, type ReactNode } from "react";

type SmoothPopoverProps = Omit<PopoverProps, "children"> & {
  children: ReactNode;
  opened: boolean;
  onChange: (opened: boolean) => void;
  /**
   * Mount the dropdown wrapper on the first render instead of on its first open.
   *
   * Without it the wrapper only appears when the popover first opens, which
   * changes the element type around `children`: React unmounts the target and
   * mounts a fresh node. A press that opens the popover (pointer enters, the
   * same gesture clicks) then starts on the old node and the browser emits no
   * `click` at all — the first press seems to do nothing. Pass `armed` where the
   * target must stay the same DOM node for the press to register.
   */
  armed?: boolean;
};

/**
 * True until the popover is first opened. A game mounts hundreds of these
 * closed, and a mounted dropdown costs positioning hooks, a portal and effects
 * even when nothing is shown, so until then only the target renders. The ds
 * Popover root itself is context-only now (its Base UI root lives in the
 * dropdown), so a dormant SmoothPopover mounts no Base UI at all.
 */
const DormantContext = createContext(false);

function SmoothPopoverBase({
  children,
  opened,
  onChange,
  position = "top",
  withArrow = true,
  armed: alwaysArmed = false,
  ...props
}: SmoothPopoverProps) {
  const [armedOnce, setArmedOnce] = useState(opened);
  if (opened && !armedOnce) setArmedOnce(true);
  const armed = alwaysArmed || armedOnce;

  // T-0872: the ds Popover root and every element around `children` are the same in the
  // dormant and armed states, so the target keeps its DOM node across the transition. When
  // the dormant branch returned the children bare and the armed branch wrapped them in the
  // Popover, React remounted the target: a pointer that had already left never fired
  // `mouseleave` on the removed node, nobody cleared a pending hover timer, and the card
  // opened and stayed. Only the dropdown (a sibling subtree) mounts once armed.
  return (
    <Popover
      position={position}
      withArrow={withArrow}
      opened={opened}
      onChange={onChange}
      zIndex="var(--z-smooth-popover)"
      {...props}
    >
      <DormantContext value={!armed}>{children}</DormantContext>
    </Popover>
  );
}

function SmoothPopoverTarget({ children }: { children: ReactNode }) {
  // Always the ds target (it only clones the child with a stable anchor ref): same component,
  // same position in the tree, so the child node survives the dormant -> armed transition.
  return <Popover.Target>{children}</Popover.Target>;
}

/** The dropdown brings no frame of its own: the details card inside is the surface. */
function SmoothPopoverDropdown({ children, ...props }: PopoverDropdownProps) {
  const dormant = useContext(DormantContext);
  const dropdownScale = useContentScale();
  if (dormant) return null;

  return (
    <Popover.Dropdown unstyled {...props}>
      <div style={{ zoom: dropdownScale, transformOrigin: "top left" }}>{children}</div>
    </Popover.Dropdown>
  );
}

export const SmoothPopover = Object.assign(SmoothPopoverBase, {
  Target: SmoothPopoverTarget,
  Dropdown: SmoothPopoverDropdown,
});
