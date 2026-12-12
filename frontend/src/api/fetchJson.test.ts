import { describe, expect, it } from "vitest";
import { fetchJson } from "@/api/fetchJson";

function errorResponse(status: number, body: string): Response {
  return new Response(body, { status, statusText: "Error" });
}

describe("fetchJson errors", () => {
  it("a 422 with a detail shows that text, not the label or the status", async () => {
    const fetcher = () =>
      Promise.resolve(errorResponse(422, '{"detail":"That technology is exhausted."}'));
    await expect(fetchJson("/bot/x", "technologyForm", { fetcher })).rejects.toThrow(
      "That technology is exhausted.",
    );
  });

  it("carries the status programmatically while keeping it out of the message", async () => {
    const fetcher = () => Promise.resolve(errorResponse(404, ""));
    const error = await fetchJson("/bot/x", "rules topic", { fetcher }).catch(
      (caught: unknown) => caught,
    );
    expect(error).toBeInstanceOf(Error);
    expect((error as Error).message).not.toContain("404");
    expect((error as { status?: number }).status).toBe(404);
  });

  it("a non-JSON body shows a generic sentence, never the body", async () => {
    const fetcher = () => Promise.resolve(errorResponse(500, "<html>boom secret internals</html>"));
    const error = await fetchJson("/bot/x", "technologyAbilities", { fetcher }).catch(
      (caught: unknown) => caught,
    );
    expect(error).toBeInstanceOf(Error);
    expect((error as Error).message).toBe(
      "The server hit an unexpected error - try again.",
    );
    expect((error as Error).message).not.toContain("boom");
    expect((error as Error).message).not.toContain("technologyAbilities");
  });

  it("an ok response still parses JSON", async () => {
    const fetcher = () =>
      Promise.resolve(
        new Response('{"ok":true}', { status: 200, headers: { "Content-Type": "application/json" } }),
      );
    await expect(fetchJson<{ ok: boolean }>("/bot/x", "x", { fetcher })).resolves.toEqual({
      ok: true,
    });
  });
});
