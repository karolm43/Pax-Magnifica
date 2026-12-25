import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import type { ChatMessage } from "@/api/useBoardEditor";
import { useAppStore } from "@/state/appStore";
import { ChatPanel, LobbyChatPanel } from "./ChatPanel";

const sendChat = vi.fn(() => Promise.resolve());
let messages: ChatMessage[] = [];

vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ sendChat }),
  useActivityFeed: () => ({ data: { players: {} } }),
  useChat: () => ({ data: messages }),
}));
vi.mock("@/api/useDeals", () => ({
  useDealRecords: () => ({ promises: [], proposals: [], tables: [] }),
  useDealActions: () => ({}),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: { network: true, player_id: "p1" } }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [
      { discordId: "p1", color: "red", faction: "sol", userName: "Ann" },
      { discordId: "p2", color: "blue", faction: "hacan", userName: "Bob" },
      { discordId: "p3", color: "green", faction: "xxcha", userName: "Cy" },
    ],
  }),
}));

describe("ChatPanel - czat i szepty (RULES.md 47.6)", () => {
  beforeEach(() => {
    localStorage.clear();
    useAppStore.setState({ chatOpen: false });
    sendChat.mockClear();
    messages = [
      { seq: 1, sender: "p2", to: null, whisper: false, text: "hello all", at: 0 },
      // Cudzy szept: backend nie wysyła treści - widać tylko, KTO do KOGO szepcze.
      { seq: 2, sender: "p2", to: "p3", whisper: true, text: null, at: 1 },
      { seq: 3, sender: "p3", to: "p1", whisper: true, text: "deal?", at: 2 },
    ];
  });

  it("zwinięty: mała ikonka z licznikiem nieprzeczytanych", () => {
    render(<ChatPanel />);
    const launcher = screen.getByRole("button", { name: "Open chat (3 unread)" });
    // The launcher shares the right foot with the open panel.
    expect(launcher.getAttribute("data-window-slot")).toBe("chat");
    expect(screen.queryByRole("region", { name: "Chat" })).toBeNull();
  });

  it("cudzy szept pokazuje tylko fakt szeptu, mój szept - treść", () => {
    render(<ChatPanel />);
    fireEvent.click(screen.getByRole("button", { name: /Open chat/ }));
    const panel = screen.getByRole("region", { name: "Chat" });
    const lines = within(panel).getAllByRole("listitem");
    expect(lines[0].textContent).toContain("hello all");
    expect(lines[1].textContent).toContain("whispers to");
    expect(lines[2].textContent).toContain("deal?");
    // Otwarcie = przeczytane; minimalizacja wraca do ikonki bez licznika.
    fireEvent.click(within(panel).getByRole("button", { name: "Minimize chat" }));
    expect(screen.getByRole("button", { name: "Open chat" })).toBeTruthy();
  });

  it("C toggles without stealing focus; opening from the button still focuses", () => {
    render(<ChatPanel />);

    // The C shortcut flips the store directly (T-0425): no focus steal, so the
    // next C is not swallowed by the typing guard.
    act(() => useAppStore.getState().toggleChat());
    expect(screen.getByRole("region", { name: "Chat" })).toBeTruthy();
    expect(document.activeElement).not.toBe(screen.getByRole("textbox", { name: "Message" }));

    act(() => useAppStore.getState().toggleChat());
    fireEvent.click(screen.getByRole("button", { name: /Open chat/ }));
    expect(document.activeElement).toBe(screen.getByRole("textbox", { name: "Message" }));
  });

  it("lobby chat: system lines muted, chat text is plain text (never HTML), send works", async () => {
    const send = vi.fn((_text: string) => Promise.resolve(true));
    render(
      <LobbyChatPanel
        source={{
          lines: [
            { seq: 1, kind: "system", sender: null, display: "The host set the game to 12 victory points" },
            { seq: 2, kind: "chat", sender: "Anna", display: "<img src=x onerror=alert(1)> hello" },
          ],
          send,
        }}
      />,
    );
    const panel = screen.getByRole("region", { name: "Lobby chat" });
    // The markup is shown literally, not interpreted.
    expect(panel.textContent).toContain("<img src=x onerror=alert(1)> hello");
    expect(panel.querySelector("img")).toBeNull();
    expect(panel.textContent).toContain("The host set the game to 12 victory points");

    const input = screen.getByRole("textbox", { name: "Lobby message" });
    fireEvent.change(input, { target: { value: "  <b>hi</b> table  " } });
    fireEvent.click(screen.getByRole("button", { name: "Send lobby message" }));
    expect(send).toHaveBeenCalledWith("<b>hi</b> table");
    await waitFor(() => expect((input as HTMLInputElement).value).toBe(""));
  });

  it("szept: wybór gracza chipem i wysłanie Enterem", async () => {
    render(<ChatPanel />);
    fireEvent.click(screen.getByRole("button", { name: /Open chat/ }));
    fireEvent.click(screen.getByRole("button", { name: "Whisper to Bob" }));
    const input = screen.getByRole("textbox", { name: "Message" });
    fireEvent.change(input, { target: { value: "  secret  " } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(sendChat).toHaveBeenCalledWith("p1", "secret", "p2");
    await waitFor(() => expect((input as HTMLInputElement).value).toBe(""));
    // „All” = do wszystkich.
    fireEvent.click(screen.getByRole("button", { name: "All" }));
    fireEvent.change(input, { target: { value: "hi" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(sendChat).toHaveBeenLastCalledWith("p1", "hi", null);
  });
});
