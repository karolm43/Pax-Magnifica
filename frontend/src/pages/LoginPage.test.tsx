/*
 * Login screen (T-0837): success lands in the lobby, the backend's error
 * (wrong password) shows inline, arriving already logged in bounces to the
 * lobby once, and a double click sends one login request.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { LoginPage } from "./LoginPage";

type Call = { path: string; init?: RequestInit };

function json(status: number, body: unknown): Promise<Response> {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

/** `me` is what GET /account/me answers; `login` the POST /account/login one. */
function stubFetch(handlers: {
  me: () => Promise<Response>;
  login?: (init?: RequestInit) => Promise<Response>;
}) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init?: RequestInit) => {
      calls.push({ path, init });
      if (path === "/bot/account/me") return handlers.me();
      if (path === "/bot/account/login") {
        return handlers.login ? handlers.login(init) : json(200, { id: 1, nick: "Alice", admin: false, blocked: false });
      }
      return json(404, { detail: "Not found." });
    }),
  );
  return calls;
}

function renderLogin() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/lobby" element={<h1>Lobby home</h1>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}

const loggedOut = () => json(401, { detail: "Not logged in." });

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("LoginPage", () => {
  it("signs in and lands in the lobby", async () => {
    const calls = stubFetch({ me: loggedOut });
    renderLogin();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Nick"), "Alice");
    await user.type(screen.getByLabelText("Password"), "secret");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("heading", { name: "Lobby home" })).toBeVisible();
    const loginCall = calls.find((c) => c.path === "/bot/account/login");
    expect(JSON.parse(loginCall!.init!.body as string)).toEqual({
      nick: "Alice",
      password: "secret",
    });
  });

  it("shows the backend error for a wrong password and stays", async () => {
    stubFetch({
      me: loggedOut,
      login: () => json(401, { detail: "Wrong nick or password." }),
    });
    renderLogin();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Nick"), "Alice");
    await user.type(screen.getByLabelText("Password"), "nope");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Wrong nick or password.");
    expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
    expect(screen.queryByRole("heading", { name: "Lobby home" })).toBeNull();
  });

  it("sends an already logged-in visitor straight to the lobby, once", async () => {
    const calls = stubFetch({
      me: () => json(200, { id: 1, nick: "Alice", admin: false, blocked: false }),
    });
    renderLogin();
    expect(await screen.findByRole("heading", { name: "Lobby home" })).toBeVisible();
    expect(calls.some((c) => c.path === "/bot/account/login")).toBe(false);
  });

  it("sends one login request on a double click", async () => {
    const gate = deferred<Response>();
    const calls = stubFetch({ me: loggedOut, login: () => gate.promise });
    renderLogin();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Nick"), "Alice");
    await user.type(screen.getByLabelText("Password"), "secret");
    const button = screen.getByRole("button", { name: "Sign in" });
    await user.click(button);
    await user.click(button).catch(() => undefined);

    await waitFor(() =>
      expect(calls.filter((c) => c.path === "/bot/account/login")).toHaveLength(1),
    );
    gate.resolve(
      new Response(JSON.stringify({ id: 1, nick: "Alice", admin: false, blocked: false }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    expect(await screen.findByRole("heading", { name: "Lobby home" })).toBeVisible();
  });

  it("asks for both fields instead of sending an empty login", async () => {
    const calls = stubFetch({ me: loggedOut });
    renderLogin();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Enter your nick and password.",
    );
    await waitFor(() =>
      expect(calls.some((c) => c.path === "/bot/account/login")).toBe(false),
    );
  });
});
