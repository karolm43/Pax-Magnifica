import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BugReportButton } from "./BugReportButton";

type CaptureOptions = { filter?: (node: HTMLElement) => boolean };

const toPngMock = vi.hoisted(() =>
  vi.fn<(node: HTMLElement, options?: CaptureOptions) => Promise<string>>(),
);

// The real captureScreenshot and the real report window: only html-to-image is mocked.
vi.mock("html-to-image", () => ({ toPng: toPngMock }));

beforeEach(() => {
  toPngMock.mockReset();
  toPngMock.mockResolvedValue("data:image/png;base64,shot");
});

afterEach(() => {
  document.body.innerHTML = "";
  vi.restoreAllMocks();
});

describe("BugReportButton with the real report window", () => {
  it("the filter refuses the actual dialog portal and its backdrop", async () => {
    render(
      <>
        <div id="board" data-testid="board" />
        <BugReportButton />
      </>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Report bug" }));
    await waitFor(() => expect(toPngMock).toHaveBeenCalledTimes(1));

    const marker = document.querySelector("[data-bug-report-window]");
    expect(marker).not.toBeNull();
    const popup = marker?.closest("[data-ds-window]");
    expect(popup).not.toBeNull();
    let portal: Element = marker!;
    while (portal.parentElement && portal.parentElement.id !== "ds-portal-root") {
      portal = portal.parentElement;
    }
    expect(portal.parentElement?.id).toBe("ds-portal-root");
    const backdrop = portal.querySelector(".ds-modal-backdrop");
    expect(backdrop).not.toBeNull();

    const filter = toPngMock.mock.calls[0]?.[1]?.filter;
    expect(typeof filter).toBe("function");
    const kept = (target: Node): boolean => {
      for (let cur: Node | null = target; cur && cur !== document.body; cur = cur.parentNode) {
        if (!filter!(cur as HTMLElement)) return false;
      }
      return true;
    };
    expect(kept(popup!)).toBe(false);
    expect(kept(backdrop!)).toBe(false);
    expect(kept(marker!)).toBe(false);
    expect(kept(document.getElementById("board")!)).toBe(true);
  });
});
