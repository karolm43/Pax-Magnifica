import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { PageFrame } from "./PageFrame";

it("keeps return and optional actions beside the page title, outside the reading area", () => {
  render(
    <PageFrame title="Rules" back={<a href="/">Main menu</a>} actions={<button>Share</button>}>
      <article>Overview</article>
    </PageFrame>,
  );
  const bar = within(screen.getByRole("banner"));
  expect(bar.getByRole("link", { name: "Main menu" })).toHaveAttribute("href", "/");
  expect(bar.getByRole("heading", { name: "Rules", level: 1 })).toBeVisible();
  expect(bar.getByRole("button", { name: "Share" })).toBeVisible();
  expect(within(screen.getByRole("main", { name: "Rules" })).getByRole("article")).toBeVisible();
});
