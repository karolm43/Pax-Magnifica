import cx from "clsx";
import type { SizeKey } from "./styleProps";
import classes from "./ds.module.css";

/**
 * The role of a button decides its look, never the window it sits in:
 * - `primary`: the gold plate. Exactly one per surface, the step that moves the game on.
 * - `default`: the quiet dark plate with a hairline edge. Everything else.
 * - `subtle`: no plate until hovered. Tools, "cancel" next to a `default`.
 * - `danger`: cannot be taken back (remove, leave, reset).
 *
 * `filled` and `light` are not roles but the "on" state of a toggle (blue = selected).
 */
export type ButtonRole = "primary" | "default" | "subtle" | "danger";
export type ButtonVariant = ButtonRole | "filled" | "light";

/**
 * Is this element a main (gold) button — the `primary` role (`button_primary`
 * class), a gold button with its own class marked `data-sound="confirm"`, or a
 * silent-on-click gold button marked `data-main` (its game event answers the
 * click; see the strategy pick's confirm plate). One test, used by the
 * interface sounds (`shared/audio/uiSounds`).
 */
export function isMainButton(el: Element): boolean {
  if (el.closest('[data-sound="confirm"]') || el.hasAttribute("data-main")) return true;
  const cls = el.getAttribute("class") ?? "";
  return cls.split(/\s+/).some((token) => token.includes("button_primary"));
}

/**
 * The same look for a native `<button>` (hold-to-roll buttons, buttons that bring their own
 * children). Long labels wrap instead of being cut. `kind` says what an action is about with a
 * thin edge: set `--ds-btn-edge` to the signal colour.
 */
export function buttonClass(
  role: ButtonVariant = "default",
  size: SizeKey = "md",
  ...extra: Parameters<typeof cx>
): string {
  return cx(classes.button, classes[`button_${role}`], classes[`btn_${size}`], classes.buttonWrap, ...extra);
}
