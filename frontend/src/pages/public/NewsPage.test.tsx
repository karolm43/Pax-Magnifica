/**
 * "What's new" page (T-0483): the changelog renders newest first, entry
 * links keep the return context, and opening the page marks news as seen.
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import {
  WHATS_NEW_ENTRIES,
  WHATS_NEW_SEEN_KEY,
  formatWhatsNewDate,
  hasUnseenWhatsNew,
  readSeenWhatsNewIds,
} from "@/content/whatsNew";
import { NewsPage } from "./NewsPage";

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/news" element={<NewsPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("NewsPage", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    localStorage.clear();
  });

  it("renders every entry as a list item, newest first", () => {
    renderAt("/news");
    expect(screen.getByRole("heading", { name: "What's new" })).toBeVisible();
    expect(screen.getAllByRole("listitem")).toHaveLength(WHATS_NEW_ENTRIES.length);

    const headings = screen
      .getAllByRole("heading", { level: 2 })
      .map((heading) => heading.textContent);
    expect(headings).toEqual(WHATS_NEW_ENTRIES.map((entry) => entry.title));

    const first = WHATS_NEW_ENTRIES[0];
    expect(screen.getByText(first.body)).toBeVisible();
    const time = document.querySelector("time");
    expect(time).toHaveAttribute("dateTime", first.date);
    expect(time).toHaveTextContent(formatWhatsNewDate(first.date));
  });

  it("links entry titles with a href to their page, keeping the return context", () => {
    renderAt("/news?from=game&game=local-1");
    const linked = WHATS_NEW_ENTRIES.find((entry) => entry.href);
    expect(linked).toBeDefined();
    expect(screen.getByRole("link", { name: linked!.title })).toHaveAttribute(
      "href",
      `${linked!.href}?from=game&game=local-1`,
    );
  });

  it("marks everything seen on open", () => {
    expect(readSeenWhatsNewIds()).toEqual([]);
    expect(hasUnseenWhatsNew()).toBe(true);

    renderAt("/news");

    expect(JSON.parse(localStorage.getItem(WHATS_NEW_SEEN_KEY)!)).toEqual(
      WHATS_NEW_ENTRIES.map((entry) => entry.id),
    );
    expect(readSeenWhatsNewIds()).toEqual(WHATS_NEW_ENTRIES.map((entry) => entry.id));
    expect(hasUnseenWhatsNew()).toBe(false);
  });
});
