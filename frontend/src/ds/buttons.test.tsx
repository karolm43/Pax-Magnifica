import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Button } from "./buttons";
import { buttonClass, type ButtonRole } from "./buttonClass";
import classes from "./ds.module.css";

const ROLES: ButtonRole[] = ["primary", "default", "subtle", "danger"];

describe("button roles", () => {
  it("is the primary of its surface when no role is given", () => {
    render(<Button>Pay</Button>);
    expect(screen.getByRole("button", { name: "Pay" })).toHaveClass(classes.button_primary);
  });

  it.each(ROLES)("draws %s the same for Button and for a native button", (role) => {
    render(
      <>
        <Button variant={role} size="lg">Design system</Button>
        <button type="button" className={buttonClass(role, "lg")}>Native</button>
      </>,
    );
    for (const name of ["Design system", "Native"]) {
      const button = screen.getByRole("button", { name });
      expect(button).toHaveClass(classes.button, classes[`button_${role}`], classes.btn_lg);
    }
  });

  it("keeps every role visually apart", () => {
    expect(new Set(ROLES.map((role) => classes[`button_${role}`])).size).toBe(ROLES.length);
  });

  it("wraps long labels of native buttons and takes layout classes", () => {
    const list = buttonClass("primary", "md", "grow", false && "never").split(" ");
    expect(list).toContain(classes.buttonWrap);
    expect(list).toContain("grow");
    expect(list).not.toContain("never");
  });

  it("is disabled while loading", () => {
    render(<Button loading>Send</Button>);
    expect(screen.getByRole("button", { name: /Send/ })).toBeDisabled();
  });
});
