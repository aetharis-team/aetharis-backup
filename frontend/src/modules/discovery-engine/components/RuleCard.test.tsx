import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import RuleCard from "./RuleCard";
import type { RuleResponse } from "../types";

const baseRule: RuleResponse = {
  id: "r1",
  name: "High Proper Motion",
  description: "Detects stars with unusual proper motion",
  conditions: [{ field: "pm_total", operator: ">", value: 100 }],
  priority: "high",
  enabled: true,
  is_preset: true,
  tags: ["astrometric"],
  created_at: "2026-01-01T00:00:00Z",
};

describe("RuleCard", () => {
  it("renders name, priority badge, and conditions", () => {
    render(<RuleCard rule={baseRule} onToggle={vi.fn()} onDelete={vi.fn()} />);
    expect(screen.getByText("High Proper Motion")).toBeInTheDocument();
    expect(screen.getByText("high")).toBeInTheDocument();
    expect(screen.getByText(/pm_total/)).toBeInTheDocument();
  });

  it("shows preset badge for preset rules", () => {
    render(<RuleCard rule={baseRule} onToggle={vi.fn()} onDelete={vi.fn()} />);
    expect(screen.getByText(/preset/i)).toBeInTheDocument();
  });

  it("hides delete button for preset rules", () => {
    render(<RuleCard rule={baseRule} onToggle={vi.fn()} onDelete={vi.fn()} />);
    expect(screen.queryByRole("button", { name: /delete/i })).not.toBeInTheDocument();
  });

  it("shows delete button for custom rules and calls onDelete", async () => {
    const customRule = { ...baseRule, is_preset: false };
    const onDelete = vi.fn();
    const user = userEvent.setup();
    render(<RuleCard rule={customRule} onToggle={vi.fn()} onDelete={onDelete} />);
    await user.click(screen.getByRole("button", { name: /delete/i }));
    expect(onDelete).toHaveBeenCalledWith("r1");
  });

  it("renders toggle and calls onToggle", async () => {
    const onToggle = vi.fn();
    const user = userEvent.setup();
    render(<RuleCard rule={baseRule} onToggle={onToggle} onDelete={vi.fn()} />);
    await user.click(screen.getByRole("checkbox"));
    expect(onToggle).toHaveBeenCalledWith("r1");
  });

  it("renders tags", () => {
    render(<RuleCard rule={baseRule} onToggle={vi.fn()} onDelete={vi.fn()} />);
    expect(screen.getByText("astrometric")).toBeInTheDocument();
  });
});
