import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BugReportButton } from "./BugReportButton";

const captureMock = vi.hoisted(() =>
  vi.fn<(options?: { signal?: AbortSignal; waitForWindow?: boolean }) => Promise<string | null>>(),
);
vi.mock("./captureScreenshot", () => ({ captureScreenshot: captureMock }));

type Deferred = { promise: Promise<string | null>; resolve: (value: string | null) => void };

function deferred(): Deferred {
  let resolve!: (value: string | null) => void;
  const promise = new Promise<string | null>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}

function okResponse(): Response {
  return new Response('{"report_id":"r-1"}', {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

function bodyText(init?: RequestInit): string {
  return typeof init?.body === "string" ? init.body : "";
}

function stubFetch(): ReturnType<typeof vi.fn> {
  const fn = vi.fn(() => Promise.resolve(okResponse()));
  vi.stubGlobal("fetch", fn);
  return fn;
}

async function resolveShot(run: Deferred, value: string | null): Promise<void> {
  await act(async () => {
    run.resolve(value);
    await run.promise;
    await Promise.resolve();
  });
}

const dialog = () => screen.findByRole("dialog", { name: "Report a bug" });
const sendButton = () => screen.getByRole("button", { name: "Send report" });

beforeEach(() => {
  captureMock.mockReset();
  stubFetch();
  window.history.replaceState(null, "", "/game");
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("BugReportButton", () => {
  it("opens the window and takes text before the picture is ready", async () => {
    const run = deferred();
    captureMock.mockReturnValue(run.promise);
    render(<BugReportButton />);

    fireEvent.click(screen.getByRole("button", { name: "Report bug" }));
    const view = await dialog();
    await waitFor(() => expect(captureMock).toHaveBeenCalledTimes(1));
    const options = captureMock.mock.calls[0]?.[0];
    expect(options?.waitForWindow).toBe(true);
    expect(options?.signal).toBeInstanceOf(AbortSignal);
    expect(within(view).getByText(/Making a screenshot/)).toBeVisible();
    expect(within(view).queryByRole("img", { name: "Screenshot of your view" })).toBeNull();

    const text = within(view).getByRole("textbox", { name: "What went wrong?" });
    fireEvent.change(text, { target: { value: "board froze" } });
    expect(text).toHaveValue("board froze");

    await resolveShot(run, "data:image/png;base64,shot");
    expect(await within(view).findByRole("img", { name: "Screenshot of your view" })).toBeVisible();
    expect(within(view).getByRole("checkbox", { name: "Attach this screenshot" })).toBeChecked();
    expect(within(view).queryByText(/Making a screenshot/)).toBeNull();
    expect(text).toHaveValue("board froze");
  });

  it("keeps the window open when the picture fails and sends the description without it", async () => {
    captureMock.mockResolvedValue(null);
    const fetchMock = stubFetch();
    render(<BugReportButton />);

    fireEvent.click(screen.getByRole("button", { name: "Report bug" }));
    const view = await dialog();
    expect(await within(view).findByText(/Could not capture a screenshot/)).toBeVisible();
    expect(within(view).queryByRole("img", { name: "Screenshot of your view" })).toBeNull();
    expect(sendButton()).toBeDisabled();

    fireEvent.change(within(view).getByRole("textbox", { name: "What went wrong?" }), {
      target: { value: "failed shot" },
    });
    fireEvent.click(sendButton());
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const body = JSON.parse(bodyText(fetchMock.mock.calls[0]?.[1] as RequestInit)) as {
      description: string;
      screenshot: string | null;
    };
    expect(body.description).toBe("failed shot");
    expect(body.screenshot).toBeNull();
    expect(await within(view).findByRole("status")).toHaveTextContent("Report sent");
  });

  it("sends without waiting for the picture and ignores the picture once the report is sent", async () => {
    const run = deferred();
    captureMock.mockReturnValue(run.promise);
    const fetchMock = stubFetch();
    render(<BugReportButton />);

    fireEvent.click(screen.getByRole("button", { name: "Report bug" }));
    const view = await dialog();
    await waitFor(() => expect(captureMock).toHaveBeenCalledTimes(1));
    fireEvent.change(within(view).getByRole("textbox", { name: "What went wrong?" }), {
      target: { value: "send now" },
    });
    expect(sendButton()).toBeEnabled();
    fireEvent.click(sendButton());

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const body = JSON.parse(bodyText(fetchMock.mock.calls[0]?.[1] as RequestInit)) as {
      description: string;
      screenshot: string | null;
    };
    expect(body.description).toBe("send now");
    expect(body.screenshot).toBeNull();
    expect(await within(view).findByRole("status")).toHaveTextContent("Report sent");

    await resolveShot(run, "data:image/png;base64,late");
    expect(within(view).queryByRole("img", { name: "Screenshot of your view" })).toBeNull();
    expect(within(view).queryByRole("checkbox", { name: "Attach this screenshot" })).toBeNull();
  });

  it("keeps the picture when sending fails while it is being made", async () => {
    const run = deferred();
    captureMock.mockReturnValue(run.promise);
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new Error("network down"))
      .mockResolvedValue(okResponse());
    vi.stubGlobal("fetch", fetchMock);
    render(<BugReportButton />);

    fireEvent.click(screen.getByRole("button", { name: "Report bug" }));
    const view = await dialog();
    await waitFor(() => expect(captureMock).toHaveBeenCalledTimes(1));
    fireEvent.change(within(view).getByRole("textbox", { name: "What went wrong?" }), {
      target: { value: "retry me" },
    });
    fireEvent.click(sendButton());
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(await within(view).findByText("network down")).toBeVisible();
    expect(within(view).getByText(/Making a screenshot/)).toBeVisible();
    expect(within(view).queryByRole("img", { name: "Screenshot of your view" })).toBeNull();

    await resolveShot(run, "data:image/png;base64,shot");
    expect(await within(view).findByRole("img", { name: "Screenshot of your view" })).toBeVisible();
    expect(within(view).getByRole("checkbox", { name: "Attach this screenshot" })).toBeChecked();
    expect(sendButton()).toBeEnabled();

    fireEvent.click(sendButton());
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    const body = JSON.parse(bodyText(fetchMock.mock.calls[1]?.[1] as RequestInit)) as {
      screenshot: string | null;
    };
    expect(body.screenshot).toBe("data:image/png;base64,shot");
    expect(await within(view).findByRole("status")).toHaveTextContent("Report sent");
  });

  it.each([
    ["ticked", true],
    ["unticked", false],
  ])("a ready picture is attached only when its box is ticked (%s)", async (_name, attach) => {
    captureMock.mockResolvedValue("data:image/png;base64,shot");
    const fetchMock = stubFetch();
    render(<BugReportButton />);

    fireEvent.click(screen.getByRole("button", { name: "Report bug" }));
    const view = await dialog();
    const box = await within(view).findByRole("checkbox", { name: "Attach this screenshot" });
    expect(box).toBeChecked();
    if (!attach) fireEvent.click(box);
    if (attach) expect(box).toBeChecked();
    else expect(box).not.toBeChecked();

    fireEvent.change(within(view).getByRole("textbox", { name: "What went wrong?" }), {
      target: { value: "with or without" },
    });
    fireEvent.click(sendButton());
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const body = JSON.parse(bodyText(fetchMock.mock.calls[0]?.[1] as RequestInit)) as {
      screenshot: string | null;
    };
    expect(body.screenshot).toBe(attach ? "data:image/png;base64,shot" : null);
  });

  it("closing while the picture is made leaves nothing behind; a second click starts clean", async () => {
    const first = deferred();
    const second = deferred();
    captureMock.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    render(<BugReportButton />);

    fireEvent.click(screen.getByRole("button", { name: "Report bug" }));
    const firstView = await dialog();
    await waitFor(() => expect(captureMock).toHaveBeenCalledTimes(1));
    expect(within(firstView).getByText(/Making a screenshot/)).toBeVisible();

    fireEvent.click(within(firstView).getByRole("button", { name: "Cancel" }));
    await waitFor(() =>
      expect(screen.queryByRole("dialog", { name: "Report a bug" })).toBeNull(),
    );
    expect(screen.getByRole("button", { name: "Report bug" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Report bug" })).not.toHaveTextContent("Capturing");
    expect(captureMock.mock.calls[0]?.[0]?.signal?.aborted).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Report bug" }));
    const view = await dialog();
    await waitFor(() => expect(captureMock).toHaveBeenCalledTimes(2));
    const text = within(view).getByRole("textbox", { name: "What went wrong?" });
    fireEvent.change(text, { target: { value: "second try" } });
    expect(within(view).getByText(/Making a screenshot/)).toBeVisible();

    // The old picture resolving while the second window waits changes nothing.
    await resolveShot(first, "data:image/png;base64,old");
    expect(within(view).queryByRole("img", { name: "Screenshot of your view" })).toBeNull();
    expect(within(view).getByText(/Making a screenshot/)).toBeVisible();
    expect(text).toHaveValue("second try");

    await resolveShot(second, "data:image/png;base64,new");
    const img = await within(view).findByRole("img", { name: "Screenshot of your view" });
    expect(img).toHaveAttribute("src", "data:image/png;base64,new");
    expect(within(view).getByRole("checkbox", { name: "Attach this screenshot" })).toBeChecked();
    expect(text).toHaveValue("second try");
  });

  it("unmounting in the middle of a capture cancels it and leaves nothing behind", async () => {
    const first = render(<BugReportButton />);
    fireEvent.click(screen.getByRole("button", { name: "Report bug" }));
    first.unmount();
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 60));
    });
    expect(captureMock).not.toHaveBeenCalled();

    const run = deferred();
    captureMock.mockReturnValue(run.promise);
    const second = render(<BugReportButton />);
    fireEvent.click(screen.getByRole("button", { name: "Report bug" }));
    await waitFor(() => expect(captureMock).toHaveBeenCalledTimes(1));
    const signal = captureMock.mock.calls[0]?.[0]?.signal;
    expect(signal?.aborted).toBe(false);
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    second.unmount();
    expect(signal?.aborted).toBe(true);
    await resolveShot(run, "data:image/png;base64,late");
    expect(error).not.toHaveBeenCalled();
    error.mockRestore();
  });
});
