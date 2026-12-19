import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import { recentConsoleErrors } from "./consoleCapture";

const captureMock = vi.hoisted(() => vi.fn<() => Promise<string | null>>());
vi.mock("./captureScreenshot", () => ({ captureScreenshot: captureMock }));

import { resetAutoReportState, sendAutoReport } from "./autoReport";

type FetchFn = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

function okResponse(): Response {
  return new Response('{"report_id":"r1"}', {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

function stubFetch(impl: FetchFn) {
  const fn = vi.fn(impl);
  vi.stubGlobal("fetch", fn);
  return fn;
}

function bodyText(init?: RequestInit): string {
  return typeof init?.body === "string" ? init.body : "";
}

beforeEach(() => {
  resetAutoReportState();
  captureMock.mockReset();
  captureMock.mockResolvedValue("data:image/png;base64,shot");
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(okResponse())));
  document.querySelectorAll("[data-bug-report-toast]").forEach((el) => el.remove());
  window.history.replaceState(null, "", "/game");
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.querySelectorAll("[data-bug-report-toast]").forEach((el) => el.remove());
});

describe("sendAutoReport", () => {
  it("builds the manual payload shape plus auto/kind and shows the saved toast", async () => {
    const fetchMock = stubFetch(() => Promise.resolve(okResponse()));
    await sendAutoReport("server-5xx", "GET /bot/state 500");

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/bot/bug-report");
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("Content-Type")).toBe("application/json");
    const body = JSON.parse(bodyText(init)) as {
      description: string;
      screenshot: string | null;
      client: Record<string, unknown>;
    };
    expect(body.description).toBe("auto: server-5xx - GET /bot/state 500");
    expect(body.screenshot).toBe("data:image/png;base64,shot");
    expect(body.client).toMatchObject({
      url: window.location.href,
      userAgent: navigator.userAgent,
      viewport: {
        width: window.innerWidth,
        height: window.innerHeight,
        dpr: window.devicePixelRatio,
      },
      consoleErrors: recentConsoleErrors(),
      auto: true,
      kind: "server-5xx",
    });
    expect(screen.getByRole("status")).toHaveTextContent("Bug report saved");
  });

  it("reports one per signature (kind + detail + route) per page load", async () => {
    const fetchMock = stubFetch(() => Promise.resolve(okResponse()));
    await sendAutoReport("server-5xx", "GET /bot/a 500");
    await sendAutoReport("server-5xx", "GET /bot/a 500");
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await sendAutoReport("ui-crash", "Error: boom");
    expect(fetchMock).toHaveBeenCalledTimes(2);

    window.history.replaceState(null, "", "/other");
    await sendAutoReport("server-5xx", "GET /bot/a 500");
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("dedupes concurrent calls for the same signature (StrictMode double mount)", async () => {
    const fetchMock = stubFetch(() => Promise.resolve(okResponse()));
    await Promise.all([
      sendAutoReport("ui-crash", "Error: boom"),
      sendAutoReport("ui-crash", "Error: boom"),
    ]);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("keeps at most 5 reports per page load", async () => {
    const fetchMock = stubFetch(() => Promise.resolve(okResponse()));
    for (let i = 0; i < 7; i += 1) {
      await sendAutoReport("server-5xx", `GET /bot/x${i} 500`);
    }
    expect(fetchMock).toHaveBeenCalledTimes(5);
  });

  it("never throws and shows no toast when the report request fails", async () => {
    const fetchMock = stubFetch(() => Promise.reject(new Error("network down")));
    await expect(sendAutoReport("server-5xx", "GET /bot/x 500")).resolves.toBeUndefined();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("does not loop when the report endpoint itself returns 500", async () => {
    const fetchMock = stubFetch(() => Promise.resolve(new Response("", { status: 500 })));
    await sendAutoReport("server-5xx", "GET /bot/x 500");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("a newer toast outlives an older toast's timer", async () => {
    const timers: Array<() => void> = [];
    const fakeSetTimeout = ((handler: TimerHandler) => {
      if (typeof handler === "function") timers.push(handler as () => void);
      return timers.length;
    }) as unknown as typeof window.setTimeout;
    const fakeClearTimeout = (() => undefined) as unknown as typeof window.clearTimeout;
    const setTimeoutSpy = vi
      .spyOn(window, "setTimeout")
      .mockImplementation(fakeSetTimeout);
    const clearTimeoutSpy = vi
      .spyOn(window, "clearTimeout")
      .mockImplementation(fakeClearTimeout);
    try {
      stubFetch(() => Promise.resolve(okResponse()));
      await sendAutoReport("server-5xx", "GET /bot/a 500");
      await sendAutoReport("server-5xx", "GET /bot/b 500");
      expect(timers).toHaveLength(2);
      timers[0]?.();
      expect(screen.getByRole("status")).toHaveTextContent("Bug report saved");
      timers[1]?.();
      expect(screen.queryByRole("status")).toBeNull();
    } finally {
      setTimeoutSpy.mockRestore();
      clearTimeoutSpy.mockRestore();
    }
  });
});
