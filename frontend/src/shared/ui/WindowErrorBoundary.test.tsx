import { StrictMode, type ReactNode } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { WindowErrorBoundary } from "./WindowErrorBoundary";
import { resetAutoReportState } from "@/domains/bug-report/autoReport";

const captureMock = vi.hoisted(() => vi.fn<() => Promise<string | null>>());
vi.mock("@/domains/bug-report/captureScreenshot", () => ({ captureScreenshot: captureMock }));

function stubFetch() {
  const fn = vi.fn(
    (_input: RequestInfo | URL, _init?: RequestInit): Promise<Response> =>
      Promise.resolve(new Response('{"report_id":"r1"}', { status: 200 })),
  );
  vi.stubGlobal("fetch", fn);
  return fn;
}

function bodyText(init?: RequestInit): string {
  return typeof init?.body === "string" ? init.body : "";
}

function Thrower({ message = "boom" }: { message?: string }): ReactNode {
  throw new Error(message);
}

beforeEach(() => {
  resetAutoReportState();
  captureMock.mockReset();
  captureMock.mockResolvedValue(null);
  document.querySelectorAll("[data-bug-report-toast]").forEach((el) => el.remove());
  window.history.replaceState(null, "", "/game");
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  document.querySelectorAll("[data-bug-report-toast]").forEach((el) => el.remove());
});

describe("WindowErrorBoundary", () => {
  it("a throwing child shows the fallback by role and sends one ui-crash report", async () => {
    const fetchMock = stubFetch();
    render(
      <WindowErrorBoundary name="Battle">
        <Thrower />
      </WindowErrorBoundary>,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("This window failed.");
    expect(screen.getByRole("button", { name: "Reload view" })).toBeInTheDocument();

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const body = JSON.parse(bodyText(fetchMock.mock.calls[0][1])) as {
      description: string;
      client: Record<string, unknown>;
    };
    expect(body.description).toBe("auto: ui-crash - Battle: Error: boom");
    expect(body.client).toMatchObject({ auto: true, kind: "ui-crash" });
  });

  it("Reload view recovers the window and leaves siblings usable", () => {
    stubFetch();
    let broken = true;
    function Sometimes(): ReactNode {
      if (broken) throw new Error("oops");
      return <p>Window content</p>;
    }
    const onMap = vi.fn();
    render(
      <>
        <button type="button" onClick={onMap}>
          Map
        </button>
        <WindowErrorBoundary name="Panel">
          <Sometimes />
        </WindowErrorBoundary>
      </>,
    );

    expect(screen.getByRole("alert")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Map" }));
    expect(onMap).toHaveBeenCalledTimes(1);

    broken = false;
    fireEvent.click(screen.getByRole("button", { name: "Reload view" }));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByText("Window content")).toBeInTheDocument();
  });

  it("StrictMode double mount sends only one report", async () => {
    const fetchMock = stubFetch();
    render(
      <StrictMode>
        <WindowErrorBoundary name="Battle">
          <Thrower message="strict boom" />
        </WindowErrorBoundary>
      </StrictMode>,
    );

    expect(screen.getByRole("alert")).toBeInTheDocument();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
