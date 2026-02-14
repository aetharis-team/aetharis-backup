import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Tabs from "./Tabs";

const tabs = [
  { id: "search", label: "Search" },
  { id: "results", label: "Results" },
  { id: "anomalies", label: "Anomalies" },
];

describe("Tabs", () => {
  it("renders all tab labels", () => {
    render(<Tabs tabs={tabs} activeId="search" onChange={vi.fn()} />);
    expect(screen.getByText("Search")).toBeInTheDocument();
    expect(screen.getByText("Results")).toBeInTheDocument();
    expect(screen.getByText("Anomalies")).toBeInTheDocument();
  });

  it("marks the active tab with aria-selected", () => {
    render(<Tabs tabs={tabs} activeId="results" onChange={vi.fn()} />);
    expect(screen.getByRole("tab", { name: "Results" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Search" })).toHaveAttribute(
      "aria-selected",
      "false",
    );
  });

  it("calls onChange when a tab is clicked", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<Tabs tabs={tabs} activeId="search" onChange={onChange} />);
    await user.click(screen.getByRole("tab", { name: "Results" }));
    expect(onChange).toHaveBeenCalledWith("results");
  });

  it("navigates tabs with arrow keys", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<Tabs tabs={tabs} activeId="search" onChange={onChange} />);
    const searchTab = screen.getByRole("tab", { name: "Search" });
    searchTab.focus();
    await user.keyboard("{ArrowRight}");
    expect(onChange).toHaveBeenCalledWith("results");
  });
});
