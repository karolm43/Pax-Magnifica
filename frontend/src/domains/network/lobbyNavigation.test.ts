import { describe, expect, it } from "vitest";
import {
  joinUrl,
  normalizeAddress,
  readStartEntry,
  readWatchEntry,
  safeHome,
  watchTokenDecision,
  watchUrl,
} from "./lobbyNavigation";

const HERE = { protocol: "http:", port: "8000" };

describe("lobby navigation", () => {
  it("carries the name and my own game through the join link", () => {
    const url = new URL(joinUrl("http://10.147.17.5:8000", "Ania & Olek", "http://localhost:8001"));
    expect(url.origin).toBe("http://10.147.17.5:8000");
    expect(readStartEntry(url.search)).toEqual({
      join: true,
      name: "Ania & Olek",
      home: "http://localhost:8001",
      lobbies: false,
    });
  });

  it("carries a watch intent (name + home) to a friend's server, no seat token", () => {
    const url = new URL(watchUrl("http://10.147.17.5:8000", "Ania & Olek", "http://localhost:8001"));
    expect(url.origin).toBe("http://10.147.17.5:8000");
    expect(url.pathname).toBe("/");
    expect(readWatchEntry(url.search)).toEqual({
      watch: true,
      name: "Ania & Olek",
      home: "http://localhost:8001",
    });
    expect(url.searchParams.has("token")).toBe(false);
    expect(url.searchParams.has("join")).toBe(false);
  });

  it("reads no watch intent from a plain link", () => {
    expect(readWatchEntry("")).toEqual({ watch: false, name: "", home: null });
    expect(readWatchEntry("?watch=0&name=Olek")).toEqual({ watch: false, name: "Olek", home: null });
  });

  it("never lets a watch link replace a seated player's token (T-0512)", () => {
    const seated = { authenticated: true, spectator: false };
    expect(watchTokenDecision("seat-token", seated)).toBe("keep-seat");
    // A lobby member (authenticated, no seat yet) also keeps their token.
    expect(watchTokenDecision("member-token", { authenticated: true })).toBe("keep-seat");
  });

  it("reuses an existing spectator token and watches fresh without one (T-0512)", () => {
    expect(watchTokenDecision("watch-token", { authenticated: true, spectator: true })).toBe(
      "reuse-watch",
    );
    expect(watchTokenDecision(null, { authenticated: true, spectator: false })).toBe("new-watch");
    // A token this server does not know (stale/foreign) does not block watching.
    expect(watchTokenDecision("stale", { authenticated: false })).toBe("new-watch");
    // No identity answer at all fails closed (T-0512 attempt 2).
    expect(watchTokenDecision("stale", null)).toBe("keep-seat");
  });

  it("opens the main menu for a plain invite link", () => {
    expect(readStartEntry("")).toEqual({ join: false, name: "", home: null, lobbies: false });
  });

  it("accepts only this computer as home", () => {
    expect(safeHome("http://127.0.0.1:8000/x?y=1")).toBe("http://127.0.0.1:8000");
    expect(safeHome("http://evil.example")).toBeNull();
    expect(safeHome("http://localhost.evil.example")).toBeNull();
    expect(safeHome("javascript:alert(1)")).toBeNull();
    expect(safeHome("nonsense")).toBeNull();
  });

  it("understands addresses the way people paste them", () => {
    expect(normalizeAddress(" 10.147.17.5 ", HERE)).toBe("http://10.147.17.5:8000");
    expect(normalizeAddress("10.147.17.5:8003", HERE)).toBe("http://10.147.17.5:8003");
    expect(normalizeAddress("http://10.147.17.5:8000/game?token=x", HERE)).toBe(
      "http://10.147.17.5:8000",
    );
    expect(normalizeAddress("", HERE)).toBeNull();
    expect(normalizeAddress("not an address", HERE)).toBeNull();
    expect(normalizeAddress("file:///etc/passwd", HERE)).toBeNull();
    expect(normalizeAddress("http://user:pw@10.0.0.1", HERE)).toBeNull();
  });
});
