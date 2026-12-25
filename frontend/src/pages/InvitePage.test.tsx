/*
 * Invite registration (T-0837): a fresh invite registers and lands in the
 * lobby; used, expired and unknown invites show the backend's message
 * inline; a double click sends one register request.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { InvitePage } from "./InvitePage";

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

function stubFetch(register: (init?: RequestInit) => Promise<Response>) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init?: RequestInit) => {
      calls.push({ path, init });
      if (path === "/bot/account/me") return json(401, { detail: "Not logged in." });
      if (path === "/bot/account/register") return register(init);
      return json(404, { detail: "Not found." });
    }),
  );
  return calls;
}

function renderInvite(token = "tok-1") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/invite/${token}`]}>
        <Routes>
          <Route path="/invite/:token" element={<InvitePage />} />
          <Route path="/lobby" element={<h1>Lobby home</h1>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}

async function fillAndRegister(user: ReturnType<typeof userEvent.setup>) {
  await user.type(await screen.findByLabelText("Nick"), "Bob");
  await user.type(screen.getByLabelText("Password"), "secret");
  await user.click(screen.getByRole("button", { name: "Register" }));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("InvitePage", () => {
  it("registers through the invite and lands in the lobby", async () => {
    const calls = stubFetch(() =>
      json(201, { id: 2, nick: "Bob", admin: false, blocked: false }),
    );
    renderInvite("tok-1");
    const user = userEvent.setup();
    await fillAndRegister(user);

    expect(await screen.findByRole("heading", { name: "Lobby home" })).toBeVisible();
    const call = calls.find((c) => c.path === "/bot/account/register");
    expect(JSON.parse(call!.init!.body as string)).toEqual({
      invite_token: "tok-1",
      nick: "Bob",
      password: "secret",
    });
  });

  it.each([
    [422, "This invite has already been used."],
    [422, "This invite has expired."],
    [404, "Invite not found."],
  ])("shows the backend message for a %s invite failure and stays", async (status, detail) => {
    stubFetch(() => json(status, { detail }));
    renderInvite("tok-bad");
    const user = userEvent.setup();
    await fillAndRegister(user);

    expect(await screen.findByRole("alert")).toHaveTextContent(detail);
    expect(screen.queryByRole("heading", { name: "Lobby home" })).toBeNull();
  });

  it("shows the backend message when the nick is taken", async () => {
    stubFetch(() => json(422, { detail: "That nick is already taken." }));
    renderInvite();
    const user = userEvent.setup();
    await fillAndRegister(user);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "That nick is already taken.",
    );
  });

  it.each([
    ["The nick 'Bob' is already taken.", "Nick"],
    ["The password must be at least 8 characters long.", "Password"],
    ["This invite link has expired.", null],
  ])("%s stands at its field (T-0882)", async (detail, invalid) => {
    stubFetch(() => json(422, { detail }));
    renderInvite();
    const user = userEvent.setup();
    await fillAndRegister(user);
    expect(await screen.findByRole("alert")).toHaveTextContent(detail);
    for (const name of ["Nick", "Password"]) {
      const field = screen.getByLabelText(name);
      if (name === invalid) expect(field).toHaveAccessibleDescription(detail);
      else expect(field).toBeValid();
    }
  });

  it("sends one register request on a double click", async () => {
    const gate = deferred<Response>();
    const calls = stubFetch(() => gate.promise);
    renderInvite();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Nick"), "Bob");
    await user.type(screen.getByLabelText("Password"), "secret");
    const button = screen.getByRole("button", { name: "Register" });
    await user.click(button);
    await user.click(button).catch(() => undefined);

    await waitFor(() =>
      expect(calls.filter((c) => c.path === "/bot/account/register")).toHaveLength(1),
    );
    gate.resolve(
      new Response(JSON.stringify({ id: 2, nick: "Bob", admin: false, blocked: false }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      }),
    );
    expect(await screen.findByRole("heading", { name: "Lobby home" })).toBeVisible();
  });
});
