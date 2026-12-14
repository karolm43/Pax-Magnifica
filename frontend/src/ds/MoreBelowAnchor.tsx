import { useEffect, useLayoutEffect, useReducer, useRef, type CSSProperties } from "react";
import { MoreBelowCue } from "./MoreBelowCue";
import { useMoreBelow } from "./useMoreBelow";

/**
 * The sticky "More below" cue anchor of a scrolling box (T-0529 attempt 3, extracted from
 * AppModal's `FloatingBodyCue` and the FullscreenWindow scene shell's `SceneShellCue`, which
 * were the same component twice). Render it as the LAST child of the scrolling box: it finds
 * that box as its parent element (a layout effect fills the ref before `useMoreBelow`
 * subscribes in passive effects - the cue mounts together with its scroll box, which matters
 * when the box itself is portal-mounted after the parent's effects), shows the shared cue
 * while more content sits below, and re-measures when the content changes size without a
 * render of the owner (ResizeObserver on the box's children + MutationObserver).
 *
 * The anchor's own place is the consumer's (`className` or `style`): zero tall, stuck to the
 * bottom of the visible part, so the cue grows upward out of it and takes no room.
 */
export function MoreBelowAnchor({
  className,
  style,
}: {
  className?: string;
  style?: CSSProperties;
}) {
  const anchor = useRef<HTMLDivElement>(null);
  const body = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    body.current = anchor.current?.parentElement ?? null;
  }, []);
  const [more, scrollOn] = useMoreBelow(body);
  const [, remeasure] = useReducer((n: number) => n + 1, 0);
  useEffect(() => {
    const el = body.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const sizes = new ResizeObserver(() => remeasure());
    const watch = () => {
      sizes.disconnect();
      for (const child of Array.from(el.children)) if (child !== anchor.current) sizes.observe(child);
    };
    watch();
    const children = new MutationObserver(() => {
      watch();
      remeasure();
    });
    children.observe(el, { childList: true });
    return () => {
      sizes.disconnect();
      children.disconnect();
    };
  }, []);
  return (
    <div ref={anchor} className={className} style={style} aria-hidden={more ? undefined : true}>
      {more ? <MoreBelowCue onClick={scrollOn} /> : null}
    </div>
  );
}
