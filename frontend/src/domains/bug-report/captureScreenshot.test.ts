import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

type CaptureOptions = {
  width?: number;
  height?: number;
  pixelRatio?: number;
  cacheBust?: boolean;
  filter?: (node: HTMLElement) => boolean;
};

const toPngMock = vi.hoisted(() =>
  vi.fn<(node: HTMLElement, options?: CaptureOptions) => Promise<string>>(),
);

vi.mock("html-to-image", () => ({ toPng: toPngMock }));

type CaptureModule = typeof import("./captureScreenshot");

async function loadCapture(): Promise<CaptureModule> {
  vi.resetModules();
  return import("./captureScreenshot");
}

const originalDpr = Object.getOwnPropertyDescriptor(window, "devicePixelRatio");

function rect(x: number, y: number, w: number, h: number): DOMRect {
  return {
    x,
    y,
    left: x,
    top: y,
    right: x + w,
    bottom: y + h,
    width: w,
    height: h,
    toJSON: () => ({}),
  } as DOMRect;
}

function deferred(): { promise: Promise<string>; resolve: (value: string) => void } {
  let resolve!: (value: string) => void;
  const promise = new Promise<string>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}

async function lastOptions(): Promise<CaptureOptions> {
  const { captureScreenshot } = await loadCapture();
  expect(await captureScreenshot()).toBe("data:image/png;base64,shot");
  const call = toPngMock.mock.calls.at(-1);
  expect(call?.[0]).toBe(document.body);
  return call?.[1] ?? {};
}

beforeEach(() => {
  toPngMock.mockReset();
  toPngMock.mockResolvedValue("data:image/png;base64,shot");
});

afterEach(() => {
  document.body.innerHTML = "";
  if (originalDpr) Object.defineProperty(window, "devicePixelRatio", originalDpr);
  else Reflect.deleteProperty(window, "devicePixelRatio");
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("captureScreenshot", () => {
  it("leaves out the whole report window portal and the hidden menu, but keeps visible children", async () => {
    document.body.innerHTML = `
      <div id="root">
        <div id="board"></div>
      </div>
      <div id="offscreen-parent"><div id="visible-child"></div></div>
      <div id="ds-portal-root">
        <div id="report-portal">
          <div class="ds-modal-backdrop" id="backdrop"></div>
          <div class="modalInner">
            <div data-ds-window id="popup">
              <div data-bug-report-ignore data-bug-report-window id="report-marker"></div>
            </div>
          </div>
        </div>
        <div id="screen-menu" hidden></div>
      </div>
      <button aria-label="Report bug" data-bug-report-ignore id="trigger"></button>
    `;
    const parent = document.getElementById("offscreen-parent")!;
    parent.getBoundingClientRect = () => rect(-500, -500, 10, 10);
    const child = document.getElementById("visible-child")!;
    child.getBoundingClientRect = () => rect(100, 100, 20, 20);

    const options = await lastOptions();
    const filter = options.filter!;
    const kept = (target: Node): boolean => {
      for (let cur: Node | null = target; cur && cur !== document.body; cur = cur.parentNode) {
        if (!filter(cur as HTMLElement)) return false;
      }
      return true;
    };

    expect(filter(document.getElementById("report-portal")!)).toBe(false);
    expect(kept(document.getElementById("popup")!)).toBe(false);
    expect(kept(document.getElementById("backdrop")!)).toBe(false);
    expect(kept(document.getElementById("screen-menu")!)).toBe(false);
    expect(kept(document.getElementById("trigger")!)).toBe(false);
    expect(kept(document.getElementById("board")!)).toBe(true);
    // A parent wholly off screen must not drop a child that is visible (overflow / fixed).
    expect(kept(child)).toBe(true);
    expect(filter(document.createTextNode("text") as unknown as HTMLElement)).toBe(true);
  });

  it("caps the scale at 1 and captures the viewport", async () => {
    Object.defineProperty(window, "devicePixelRatio", { configurable: true, value: 2 });
    const options = await lastOptions();
    expect(options).toMatchObject({
      width: window.innerWidth,
      height: window.innerHeight,
      pixelRatio: 1,
      cacheBust: false,
    });
    expect(typeof options.filter).toBe("function");
  });

  it("returns null when rendering the picture fails", async () => {
    toPngMock.mockRejectedValueOnce(new Error("boom"));
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const { captureScreenshot } = await loadCapture();

    expect(await captureScreenshot()).toBeNull();
    expect(warn).toHaveBeenCalledWith("[bug-report] screenshot failed", expect.any(Error));
  });

  it("runs one capture at a time: a caller waits for its end and then takes a fresh one", async () => {
    const first = deferred();
    const second = deferred();
    toPngMock.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    const { captureScreenshot } = await loadCapture();

    const p1 = captureScreenshot();
    const p2 = captureScreenshot();
    await Promise.resolve();
    await Promise.resolve();
    expect(toPngMock).toHaveBeenCalledTimes(1);

    first.resolve("data:first");
    expect(await p1).toBe("data:first");
    await vi.waitFor(() => expect(toPngMock).toHaveBeenCalledTimes(2));
    second.resolve("data:second");
    expect(await p2).toBe("data:second");
  });

  it("does not start a queued request that was given up before its turn", async () => {
    const first = deferred();
    toPngMock.mockReturnValueOnce(first.promise).mockResolvedValue("data:fresh");
    const controller = new AbortController();
    const { captureScreenshot } = await loadCapture();

    const p1 = captureScreenshot();
    const p2 = captureScreenshot({ signal: controller.signal });
    await Promise.resolve();
    await Promise.resolve();
    expect(toPngMock).toHaveBeenCalledTimes(1);

    controller.abort();
    first.resolve("data:first");
    expect(await p1).toBe("data:first");
    expect(await p2).toBeNull();
    expect(toPngMock).toHaveBeenCalledTimes(1);

    const already = new AbortController();
    already.abort();
    expect(await captureScreenshot({ signal: already.signal })).toBeNull();
    expect(toPngMock).toHaveBeenCalledTimes(1);
  });

  it("counts a picture that never ends as failed after 60 s and frees the queue", async () => {
    vi.useFakeTimers();
    const never = new Promise<string>(() => {});
    toPngMock.mockReturnValueOnce(never);
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const { captureScreenshot } = await loadCapture();

    const pending = captureScreenshot();
    await Promise.resolve();
    await Promise.resolve();
    expect(toPngMock).toHaveBeenCalledTimes(1);

    let settled = false;
    void pending.then(() => {
      settled = true;
    });
    await vi.advanceTimersByTimeAsync(59_999);
    await Promise.resolve();
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    expect(await pending).toBeNull();
    expect(warn).toHaveBeenCalledWith("[bug-report] screenshot timed out");

    toPngMock.mockResolvedValueOnce("data:next");
    expect(await captureScreenshot()).toBe("data:next");
    expect(toPngMock).toHaveBeenCalledTimes(2);
  });

  it("waits for the report window to mount before working out its roots", async () => {
    const { captureScreenshot } = await loadCapture();
    const pending = captureScreenshot({ waitForWindow: true });
    await Promise.resolve();
    await Promise.resolve();
    expect(toPngMock).not.toHaveBeenCalled();

    document.body.innerHTML = `
      <div id="ds-portal-root">
        <div id="report-portal">
          <div class="modalInner">
            <div data-ds-window id="popup">
              <div data-bug-report-window id="report-marker"></div>
            </div>
          </div>
        </div>
      </div>
    `;
    await vi.waitFor(() => expect(toPngMock).toHaveBeenCalledTimes(1));
    expect(await pending).toBe("data:image/png;base64,shot");
    const filter = toPngMock.mock.calls[0]?.[1]?.filter;
    expect(filter?.(document.getElementById("popup")!)).toBe(false);
    expect(filter?.(document.getElementById("report-portal")!)).toBe(false);
  });
});
