/**
 * Rules index (T-0195): a topic that exists only in the PAX corpus sits inside the group of
 * its kind with the gold PAX seal — there is no separate "PAX 1.0" section, and official
 * topics carry no mark at all.
 */

import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { TopicIndexPanel } from "@/domains/rules/components/TopicIndexPanel";
import type { TopicGroup } from "@/domains/rules/types";

const GROUPS: TopicGroup[] = [
  {
    group: "components",
    label: "Components",
    entries: [
      { slug: "C_leaders", title: "Leaders", group: "components", paxOnly: true },
      { slug: "C_relics", title: "Relics", group: "components", paxOnly: false },
    ],
  },
];

function renderIndex(groups: TopicGroup[] = GROUPS) {
  return render(
    <MemoryRouter>
      <TopicIndexPanel groups={groups} activeSlug={null} />
    </MemoryRouter>,
  );
}

const section = () => screen.getByText("Components").closest("section") as HTMLElement;

describe("TopicIndexPanel PAX topics", () => {
  it("keeps a PAX-only topic inside its normal group, marked with the gold seal", () => {
    renderIndex();

    const link = within(section()).getByRole("link", { name: /Leaders/ });
    const mark = within(link).getByRole("img", { name: `${PAX_VERSION_LABEL} rulings` });
    expect(mark.querySelector("svg [data-part='hex']")).not.toBeNull();
    expect(mark).not.toHaveAttribute("data-text-only");
  });

  it("does not mark an official topic", () => {
    renderIndex();

    const link = within(section()).getByRole("link", { name: "Relics" });
    expect(within(link).queryByRole("img")).toBeNull();
  });

  it("shows no separate PAX section", () => {
    renderIndex();

    expect(screen.queryByText(PAX_VERSION_LABEL)).toBeNull();
    expect(screen.getAllByRole("link")).toHaveLength(2);
    expect(section()).toBeVisible();
  });
});
