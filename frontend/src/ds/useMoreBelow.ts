import { useEffect, useRef, useState, type RefObject } from "react";

/**
 * Leeway in px: a box scrolled to within this distance of its end has nothing more below. 8 px
 * absorbs sub-pixel rounding of `scrollHeight` / `clientHeight` and a last line's descender, but is
 * well under one 12 px text line, so a hidden line always shows the cue.
 */
export const MORE_BELOW_SLACK = 8;

/**
 * One press of "More below" scrolls 70 % of the box (a context line or two stays in view), and at
 * least this many px so a very low box still moves on by a few lines.
 */
export const MORE_BELOW_MIN_STEP = 80;

/**
 * Whether a scrolling box has content below its visible part (T-0436 battle centre, T-0437 agenda
 * card), and a function that scrolls it on. Measured after every render (the content follows the
 * game view), on scroll, on a window resize and on a resize of the box itself.
 *
 * Lives in ds (T-0529 attempt 2): the FullscreenWindow scene shell and the shared/ui windows
 * (AppModal) both need the cue, and ds must not import from shared/ui. `shared/ui/MoreBelow`
 * re-exports this hook so existing imports keep working.
 */
export function useMoreBelow(ref: RefObject<HTMLElement | null>): [boolean, () => void] {
  const [more, setMore] = useState(false);
  const measure = () => {
    const el = ref.current;
    if (!el) return;
    setMore(el.scrollHeight - el.scrollTop - el.clientHeight > MORE_BELOW_SLACK);
  };
  const measureRef = useRef(measure);
  useEffect(() => {
    measureRef.current = measure;
  });
  // After each render: a new step, decision or text changes the content height.
  useEffect(() => {
    measureRef.current();
  });
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const onChange = () => measureRef.current();
    el.addEventListener("scroll", onChange, { passive: true });
    window.addEventListener("resize", onChange);
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(onChange);
    observer?.observe(el);
    return () => {
      el.removeEventListener("scroll", onChange);
      window.removeEventListener("resize", onChange);
      observer?.disconnect();
    };
  }, [ref]);
  const scrollOn = () => {
    const el = ref.current;
    if (!el) return;
    const by = Math.max(MORE_BELOW_MIN_STEP, el.clientHeight * 0.7);
    if (typeof el.scrollBy === "function") el.scrollBy({ top: by, behavior: "smooth" });
    else el.scrollTop += by;
  };
  return [more, scrollOn];
}
