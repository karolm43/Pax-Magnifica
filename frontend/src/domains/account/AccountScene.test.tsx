/*
 * The sign-in / registration form (T-0882, T-0924): an error stands at its own field
 * and only an edit of that field clears it.
 */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { FetchJsonError } from "@/api/fetchJson";
import { AccountForm } from "./AccountScene";

describe("AccountForm", () => {
  it("typing the password keeps the missing-nick error at the nick", async () => {
    render(
      <AccountForm
        submitLabel="Sign in"
        pending={false}
        error={null}
        onSubmit={vi.fn()}
      />,
    );
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Enter your nick and password.");
    expect(screen.getByLabelText("Nick")).toBeInvalid();

    await user.type(screen.getByLabelText("Password"), "secret");
    expect(screen.getByRole("alert")).toHaveTextContent("Enter your nick and password.");
    expect(screen.getByLabelText("Nick")).toBeInvalid();
    expect(screen.getByLabelText("Password")).toBeValid();

    await user.type(screen.getByLabelText("Nick"), "Alice");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByLabelText("Nick")).toBeValid();
  });

  it("a server error about the nick is not cleared by editing the password", async () => {
    const error = new FetchJsonError("That nick is already taken.", 422);
    render(
      <AccountForm
        submitLabel="Register"
        newAccount
        pending={false}
        error={error}
        onSubmit={vi.fn()}
      />,
    );
    const user = userEvent.setup();
    expect(screen.getByRole("alert")).toHaveTextContent("That nick is already taken.");
    expect(screen.getByLabelText("Nick")).toBeInvalid();

    await user.type(screen.getByLabelText("Password"), "secret");
    expect(screen.getByRole("alert")).toHaveTextContent("That nick is already taken.");
    expect(screen.getByLabelText("Nick")).toBeInvalid();

    await user.type(screen.getByLabelText("Nick"), "A");
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
