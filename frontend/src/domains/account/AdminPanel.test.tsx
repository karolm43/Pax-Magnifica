/*
 * Admin panel (T-0839): invites, accounts and tables against a small fake of
 * `routers/accounts.py` + `routers/tables.py`. Who gets the panel at all, and where an
 * expired session leads, is the lobby's part: `LobbyPage.test.tsx`.
 */
import { StrictMode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import type { AccountView, InviteView } from "./accountApi";
import type { TableView } from "./tablesApi";
import { AdminPanel } from "./AdminPanel";

const ADMIN: AccountView = { id: 1, nick: "Root", admin: true, blocked: false };
const FUTURE = 4102444800;
const SELF_REFUSAL = "You cannot do that to your own account.";

let accounts: AccountView[];
let invites: InviteView[];
let tables: TableView[];
/** Answers that replace the fake's own, keyed by "METHOD path". */
let override: Record<string, () => Promise<Response>>;
let calls: { key: string; body: unknown }[];

const invite = (id: number, over: Partial<InviteView> = {}): InviteView => ({
  id,
  status: "open",
  created_at: 1,
  expires_at: FUTURE,
  created_by: 1,
  used_at: null,
  used_by: null,
  revoked_at: null,
  ...over,
});

const table = (table_id: string, name: string, state: string): TableView => ({
  table_id,
  name,
  visibility: "public",
  state,
  closing: false,
  creator_account_id: 2,
  host_account_id: 2,
  created_at: 1,
  save_name: null,
  invited_account_ids: [],
  members: [],
});

const json = (status: number, body: unknown) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));

function answer(key: string): Promise<Response> {
  if (key === "GET /bot/lobby") return json(200, { open: false, addresses: ["192.168.1.5"] });
  if (key === "GET /bot/admin/invites") return json(200, invites);
  if (key === "GET /bot/admin/accounts") return json(200, accounts);
  if (key === "GET /bot/tables") return json(200, tables);
  if (key === "POST /bot/admin/invites") {
    invites = [...invites, invite(12)];
    return json(201, { id: 12, token: "raw-token", expires_at: FUTURE });
  }
  const [, id, action] = /\/(?:invites|accounts|tables)\/(\w+)\/?([\w-]*)$/.exec(key) ?? [];
  if (key.startsWith("DELETE /bot/admin/invites/")) {
    invites = invites.map((i) => (i.id === Number(id) ? { ...i, status: "revoked" } : i));
    return json(200, {});
  }
  if (key.startsWith("DELETE /bot/tables/")) {
    tables = tables.filter((t) => t.table_id !== id);
    return json(200, { ok: true });
  }
  // `_admin_target`: block and delete of your own account are refused.
  if (Number(id) === ADMIN.id && (action === "block" || key.startsWith("DELETE"))) {
    return json(422, { detail: SELF_REFUSAL });
  }
  if (action === "block" || action === "unblock") {
    const blocked = action === "block";
    accounts = accounts.map((a) => (a.id === Number(id) ? { ...a, blocked } : a));
  } else if (key.startsWith("DELETE")) {
    accounts = accounts.filter((a) => a.id !== Number(id));
  }
  return json(200, { ok: true });
}

const sent = (key: string) => calls.filter((c) => c.key === key);
const writes = () => calls.filter((c) => !c.key.startsWith("GET"));
/** The button once it can be pressed (all are disabled until the running action ends). */
const button = async (name: string) => {
  await waitFor(() => expect(screen.getByRole("button", { name })).toBeEnabled());
  return screen.getByRole("button", { name });
};
const port = window.location.port ? `:${window.location.port}` : "";
const linkAt = (host: string) => `http://${host}${port}/invite/raw-token`;

function renderPanel(strict = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const tree = (
    <QueryClientProvider client={client}>
      <AdminPanel account={ADMIN} />
    </QueryClientProvider>
  );
  render(strict ? <StrictMode>{tree}</StrictMode> : tree);
  return client;
}

/** `userEvent.setup()` installs its own clipboard, so the stub goes in after it. */
function setupUser(clipboard: unknown) {
  const user = userEvent.setup();
  Object.defineProperty(navigator, "clipboard", { value: clipboard, configurable: true });
  return user;
}

const clipboardDescriptor = Object.getOwnPropertyDescriptor(navigator, "clipboard");

beforeEach(() => {
  accounts = [
    ADMIN,
    { id: 2, nick: "Bob", admin: false, blocked: false },
    { id: 3, nick: "Carol", admin: false, blocked: true },
  ];
  invites = [invite(11)];
  tables = [table("t1", "Alpha", "waiting"), table("t2", "Beta", "playing")];
  override = {};
  calls = [];
  useAppStore.getState().clearNotice();
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init?: RequestInit) => {
      const key = `${init?.method ?? "GET"} ${path}`;
      calls.push({ key, body: init?.body ? JSON.parse(init.body as string) : undefined });
      return (override[key] ?? (() => answer(key)))();
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  if (clipboardDescriptor) Object.defineProperty(navigator, "clipboard", clipboardDescriptor);
  else delete (navigator as { clipboard?: unknown }).clipboard;
});

describe("AdminPanel invites", () => {
  it("creates an invite and copies its link", async () => {
    const writeText = vi.fn(() => Promise.resolve());
    const user = setupUser({ writeText });
    renderPanel();
    await user.click(await button("Create invite link"));

    const link = linkAt("192.168.1.5");
    expect(await screen.findByLabelText(/^Invite link/)).toHaveValue(link);
    expect(screen.getByText(/Works once/)).toHaveTextContent(
      new Date(FUTURE * 1000).toLocaleString(),
    );
    await user.click(screen.getByRole("button", { name: /^Copy link/ }));
    expect(await screen.findByText("Invite link copied.")).toBeVisible();
    expect(writeText).toHaveBeenCalledWith(link);
  });

  it("on localhost offers a link for every network address of this computer", async () => {
    override["GET /bot/lobby"] = () =>
      json(200, { open: false, addresses: ["192.168.1.5", "10.147.19.1"] });
    renderPanel();
    await userEvent.click(await button("Create invite link"));
    await screen.findAllByLabelText(/^Invite link/);
    expect(
      screen.getAllByLabelText<HTMLInputElement>(/^Invite link/).map((input) => input.value),
    ).toEqual([linkAt("192.168.1.5"), linkAt("10.147.19.1")]);
    expect(screen.getByText(/only in your home network or ZeroTier/)).toBeVisible();
  });

  it("on localhost offers nothing to copy before the lobby answers", async () => {
    let release!: () => void;
    override["GET /bot/lobby"] = () =>
      new Promise((resolve) => {
        release = () =>
          resolve(new Response(JSON.stringify({ open: false, addresses: ["192.168.1.5"] })));
      });
    renderPanel();
    const create = await button("Create invite link");
    expect(sent("GET /bot/lobby")).toHaveLength(0);
    await userEvent.click(create);
    expect(await screen.findByText(/Looking up/)).toBeVisible();
    expect(screen.queryByLabelText(/^Invite link/)).toBeNull();
    expect(screen.getByText(/only in your home network or ZeroTier/)).toBeVisible();
    act(() => release());
    expect(await screen.findByLabelText(/^Invite link/)).toHaveValue(linkAt("192.168.1.5"));
  });

  it.each([
    ["fails", () => json(500, { detail: "boom" }), /Could not read/],
    ["knows no address", () => json(200, { open: false, addresses: [] }), /has no network address/],
  ])("the lobby %s: says so, then shows the link once it recovers", async (_name, bad, text) => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      override["GET /bot/lobby"] = bad;
      renderPanel();
      fireEvent.click(await button("Create invite link"));
      expect(await screen.findByText(text)).toBeVisible();
      expect(screen.queryByLabelText(/^Invite link/)).toBeNull();

      delete override["GET /bot/lobby"];
      await act(() => vi.advanceTimersByTimeAsync(3100));
      expect(await screen.findByLabelText(/^Invite link/)).toHaveValue(linkAt("192.168.1.5"));

      // Addresses known: no more lobby requests.
      const asked = sent("GET /bot/lobby").length;
      await act(() => vi.advanceTimersByTimeAsync(10_000));
      expect(sent("GET /bot/lobby")).toHaveLength(asked);
    } finally {
      vi.useRealTimers();
    }
  });

  it("at a public address uses that address and never asks the lobby", async () => {
    vi.stubGlobal("location", new URL("https://pax.example.ts.net/lobby"));
    renderPanel();
    await userEvent.click(await button("Create invite link"));
    expect(await screen.findByLabelText(/^Invite link/)).toHaveValue(
      "https://pax.example.ts.net/invite/raw-token",
    );
    expect(screen.queryByText(/only in your home network/)).toBeNull();
    expect(sent("GET /bot/lobby")).toHaveLength(0);
  });

  it("the raw token leaves the mutation cache", async () => {
    const client = renderPanel();
    await userEvent.click(await button("Create invite link"));
    await screen.findByLabelText(/^Invite link/);
    await waitFor(() =>
      expect(
        JSON.stringify(client.getMutationCache().getAll().map((m) => m.state)),
      ).not.toContain("raw-token"),
    );
  });

  it.each([
    ["missing", undefined],
    ["refused", { writeText: () => Promise.reject(new Error("denied")) }],
  ])("clipboard %s: says so and leaves the link selected", async (_name, clipboard) => {
    const user = setupUser(clipboard);
    renderPanel();
    await user.click(await button("Create invite link"));
    const input = await screen.findByLabelText<HTMLInputElement>(/^Invite link/);
    await user.click(screen.getByRole("button", { name: /^Copy link/ }));

    expect(await screen.findByText(/Could not copy/)).toBeVisible();
    expect(screen.queryByText("Invite link copied.")).toBeNull();
    expect(input).toHaveFocus();
    expect([input.selectionStart, input.selectionEnd]).toEqual([0, input.value.length]);
  });

  it("revokes an invite and takes its link off the screen", async () => {
    const user = userEvent.setup();
    renderPanel();
    await user.click(await button("Create invite link"));
    await screen.findByLabelText(/^Invite link/);
    await user.click(await button("Revoke invite #12"));
    expect(await screen.findByText(/Invite #12 · revoked/)).toBeVisible();
    expect(sent("DELETE /bot/admin/invites/12")).toHaveLength(1);
    expect(screen.queryByLabelText(/^Invite link/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Revoke invite #12" })).toBeNull();
  });

  it("an expired or used invite is named so and cannot be revoked", async () => {
    invites = [invite(11, { expires_at: 1000 }), invite(13, { status: "used", used_at: 2 })];
    renderPanel();
    expect(await screen.findByText(/Invite #11 · expired/)).toBeVisible();
    expect(screen.getByText(/Invite #13 · used/)).toBeVisible();
    expect(screen.queryByRole("button", { name: /^Revoke/ })).toBeNull();
  });
});

describe("AdminPanel accounts", () => {
  it("blocks and unblocks without asking", async () => {
    const user = userEvent.setup();
    renderPanel();
    await user.click(await button("Block Bob"));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(await button("Unblock Bob")).toBeVisible();
    await user.click(await button("Unblock Carol"));
    expect(await button("Block Carol")).toBeVisible();
    expect(writes().map((c) => c.key)).toEqual([
      "POST /bot/admin/accounts/2/block",
      "POST /bot/admin/accounts/3/unblock",
    ]);
  });

  it("delete asks first: cancel sends nothing, confirm deletes", async () => {
    const user = userEvent.setup();
    renderPanel();
    await user.click(await button("Delete Bob"));
    expect(await screen.findByRole("dialog", { name: "Delete Bob?" })).toBeVisible();
    await user.click(await button("Cancel"));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(writes()).toEqual([]);

    await user.click(await button("Delete Bob"));
    await user.click(await button("Delete the account"));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Block Bob" })).toBeNull());
    expect(writes().map((c) => c.key)).toEqual(["DELETE /bot/admin/accounts/2"]);
  });

  it("blocking your own account shows the server's refusal", async () => {
    renderPanel();
    await userEvent.click(await button("Block Root"));
    expect(await screen.findByText(SELF_REFUSAL)).toBeVisible();
    expect(await button("Block Root")).toBeEnabled();
  });

  it("deleting your own account shows the refusal with no dialog over it", async () => {
    const user = userEvent.setup();
    renderPanel();
    await user.click(await button("Delete Root"));
    await user.click(await button("Delete the account"));
    expect(await screen.findByText(SELF_REFUSAL)).toBeVisible();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(await button("Block Root")).toBeVisible();
  });

  it("a new password is sent and shown once, and kept nowhere else", async () => {
    const secret = "brand-new-pw-123";
    const user = userEvent.setup();
    const client = renderPanel();
    await user.click(await button("Reset password for Bob"));
    await user.type(await screen.findByLabelText("New password for Bob"), secret);
    await user.click(await button("Set password"));

    expect(await screen.findByText(new RegExp(secret))).toBeVisible();
    expect(writes()).toEqual([
      { key: "POST /bot/admin/accounts/2/reset-password", body: { password: secret } },
    ]);
    expect(screen.queryByLabelText("New password for Bob")).toBeNull();
    const kept = () => JSON.stringify([
      client.getQueryCache().getAll().map((q) => [q.queryKey, q.state]),
      client.getMutationCache().getAll().map((m) => m.state),
      window.location.href,
      { ...localStorage },
      { ...sessionStorage },
      useAppStore.getState().notice,
    ]);
    await waitFor(() => expect(kept()).not.toContain(secret));

    // The next action takes it off the screen.
    await user.click(await button("Block Bob"));
    await waitFor(() => expect(screen.queryByText(new RegExp(secret))).toBeNull());
  });

  it("a refused password stays in the field to correct, but not in the cache", async () => {
    override["POST /bot/admin/accounts/2/reset-password"] = () =>
      json(422, { detail: "The password must be at least 8 characters long." });
    const user = userEvent.setup();
    const client = renderPanel();
    await user.click(await button("Reset password for Bob"));
    await user.type(await screen.findByLabelText("New password for Bob"), "shorty");
    await user.click(await button("Set password"));
    expect(await screen.findByText(/at least 8 characters/)).toBeVisible();
    expect(screen.getByLabelText("New password for Bob")).toHaveValue("shorty");
    await waitFor(() =>
      expect(
        JSON.stringify(client.getMutationCache().getAll().map((m) => m.state)),
      ).not.toContain("shorty"),
    );
  });
});

describe("AdminPanel tables", () => {
  it.each([
    ["running", "Beta", "t2", /A game is running/],
    ["waiting", "Alpha", "t1", /If one has started since/],
  ])("closing a %s table asks first", async (_state, name, id, text) => {
    const user = userEvent.setup();
    renderPanel();
    await user.click(await button(`Close ${name}`));
    expect(await screen.findByRole("dialog", { name: `Close ${name}?` })).toHaveTextContent(text);
    expect(writes()).toEqual([]);
    await user.click(await button("Close the table"));
    expect(await screen.findByText(`Table ${name} closed.`)).toBeVisible();
    expect(writes().map((c) => c.key)).toEqual([`DELETE /bot/tables/${id}`]);
  });
});

describe("AdminPanel requests", () => {
  it("shows a 403 on a list and on an action", async () => {
    override["GET /bot/admin/invites"] = () => json(403, { detail: "Invites refused." });
    override["POST /bot/admin/accounts/2/block"] = () => json(403, { detail: "Block refused." });
    renderPanel();
    expect(await screen.findByText("Invites refused.")).toBeVisible();
    await userEvent.click(await button("Block Bob"));
    expect(await screen.findByText("Block refused.")).toBeVisible();
  });

  it.each([
    ["GET /bot/admin/invites", "Revoke invite #11"],
    ["GET /bot/admin/accounts", "Block Bob"],
  ])("a failed %s can be tried again", async (key, row) => {
    override[key] = () => json(500, { detail: "List failed." });
    renderPanel();
    expect(await screen.findByText("List failed.")).toBeVisible();
    delete override[key];
    await userEvent.click(await button("Try again"));
    expect(await button(row)).toBeVisible();
    expect(screen.queryByText("List failed.")).toBeNull();
  });

  it("buttons stay off until the list is refreshed", async () => {
    let release!: () => void;
    renderPanel();
    const remove = await button("Delete Bob");
    override["GET /bot/admin/accounts"] = () =>
      new Promise((resolve) => {
        release = () => resolve(new Response(JSON.stringify(accounts)));
      });
    fireEvent.click(await button("Block Bob"));
    await waitFor(() => expect(sent("GET /bot/admin/accounts")).toHaveLength(2));
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)));
    expect(remove).toBeDisabled();
    act(() => release());
    expect(await button("Unblock Bob")).toBeVisible();
  });

  it("a failed refresh after a successful action is the list's error, not the action's", async () => {
    renderPanel();
    await userEvent.click(await button("Delete Bob"));
    override["GET /bot/admin/accounts"] = () => json(500, { detail: "List failed." });
    await userEvent.click(await button("Delete the account"));
    expect(await screen.findByText("Account Bob deleted.")).toBeVisible();
    expect(screen.getAllByText("List failed.")).toHaveLength(1);
    expect(screen.queryByText("Action not allowed")).toBeNull();
  });

  it("two clicks before the answer send one request", async () => {
    let release!: () => void;
    override["POST /bot/admin/invites"] = () =>
      new Promise((resolve) => {
        release = () => resolve(new Response(JSON.stringify({ id: 12, token: "x", expires_at: 1 })));
      });
    renderPanel();
    const create = await button("Create invite link");
    // Same tick, no re-render in between: only the in-flight guard can stop the second.
    act(() => {
      create.click();
      create.click();
    });
    await waitFor(() => expect(sent("POST /bot/admin/invites")).toHaveLength(1));
    act(() => release());
    expect(await screen.findByLabelText(/^Invite link/)).toBeVisible();
    expect(sent("POST /bot/admin/invites")).toHaveLength(1);
  });

  it("the second click of a double click does not undo a block already answered", async () => {
    renderPanel();
    fireEvent.click(await button("Block Bob"), { detail: 1 });
    fireEvent.click(await button("Unblock Bob"), { detail: 2 });
    await act(async () => {});
    expect(writes().map((c) => c.key)).toEqual(["POST /bot/admin/accounts/2/block"]);
  });

  it("StrictMode double mount writes nothing; one click still sends one request", async () => {
    renderPanel(true);
    await button("Block Bob");
    expect(writes()).toEqual([]);
    await userEvent.click(await button("Create invite link"));
    expect(await screen.findByLabelText(/^Invite link/)).toBeVisible();
    expect(writes()).toHaveLength(1);
  });
});
