import type { ComponentProps, ReactNode, Ref } from "react";
import hud from "@/shared/ui/hudChrome.module.css";
import styles from "./TacticalActionWindow.module.css";

type DataAttrs = { [key: `data-${string}`]: unknown };

/**
 * The one action-panel frame (T-0640, T-0641): a fixed-anchor plate under the phase strip with
 * a header and a body. The tactical action window and the granted-production host both mount
 * this component so every step and every granted production sits in the same frame, at the same
 * anchor, and can grow down/right without moving its top-left corner.
 */
export function ActionPanelFrame({
  label,
  heading,
  icon,
  className,
  asideRef,
  asideProps,
  headProps,
  headExtra,
  bodyClassName,
  bodyHidden,
  bodyProps,
  children,
  after,
}: {
  label: string;
  heading: string;
  icon?: ReactNode;
  className?: string;
  asideRef?: Ref<HTMLElement>;
  asideProps?: Omit<ComponentProps<"aside">, "ref" | "className" | "aria-label" | "children"> &
    DataAttrs;
  headProps?: Omit<ComponentProps<"header">, "className" | "children"> & DataAttrs;
  headExtra?: ReactNode;
  bodyClassName?: string;
  bodyHidden?: boolean;
  bodyProps?: Omit<ComponentProps<"div">, "className" | "hidden" | "children"> & DataAttrs;
  children: ReactNode;
  after?: ReactNode;
}) {
  return (
    <aside
      ref={asideRef}
      aria-label={label}
      className={`${hud.plate} ${styles.window}${className ? ` ${className}` : ""}`}
      {...asideProps}
    >
      <header className={`${hud.plateHead} ${styles.windowHead}`} {...headProps}>
        {icon}
        <span
          className={`${hud.plateTitle} ${styles.windowTitle}`}
          role="heading"
          aria-level={2}
          title={heading}
        >
          {heading}
        </span>
        {headExtra}
      </header>
      <div
        className={bodyClassName ?? styles.windowBody}
        hidden={bodyHidden}
        {...bodyProps}
      >
        {children}
      </div>
      {after}
    </aside>
  );
}

export default ActionPanelFrame;
