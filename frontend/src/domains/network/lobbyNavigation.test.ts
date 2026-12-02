import { describe, expect, it } from "vitest";
import { joinUrl, normalizeAddress, readStartEntry, safeHome } from "./lobbyNavigation";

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
