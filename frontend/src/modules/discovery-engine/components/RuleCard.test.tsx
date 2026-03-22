import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import RuleCard from "./RuleCard";
import type { RuleResponse } from "@/api/types";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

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
  it("renders name, priority badge, and conditions after expand", async () => {
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleCard rule={baseRule} onToggle={vi.fn()} onDelete={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText("High Proper Motion")).toBeInTheDocument();
    expect(screen.getByText("high")).toBeInTheDocument();
    // Conditions hidden by default -- expand first
    expect(screen.queryByText(/pm_total/)).not.toBeInTheDocument();
    await user.click(screen.getByText(/Show conditions/i));
    expect(screen.getByText(/pm_total/)).toBeInTheDocument();
  });

  it("shows preset badge for preset rules", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleCard rule={baseRule} onToggle={vi.fn()} onDelete={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText(/preset/i)).toBeInTheDocument();
  });

  it("hides delete button for preset rules", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleCard rule={baseRule} onToggle={vi.fn()} onDelete={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.queryByRole("button", { name: /delete/i })).not.toBeInTheDocument();
  });

  it("shows delete button for custom rules and calls onDelete", async () => {
    const customRule = { ...baseRule, is_preset: false };
    const onDelete = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleCard rule={customRule} onToggle={vi.fn()} onDelete={onDelete} />
      </I18nextProvider>
    );
    await user.click(screen.getByRole("button", { name: /remove/i }));
    expect(onDelete).toHaveBeenCalledWith("r1");
  });

  it("renders toggle and calls onToggle for custom rules", async () => {
    const customRule = { ...baseRule, is_preset: false };
    const onToggle = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleCard rule={customRule} onToggle={onToggle} onDelete={vi.fn()} />
      </I18nextProvider>
    );
    await user.click(screen.getByRole("checkbox"));
    expect(onToggle).toHaveBeenCalledWith("r1");
  });

  it("disables toggle for preset rules when canTogglePreset is false", () => {
    const onToggle = vi.fn();
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleCard rule={baseRule} onToggle={onToggle} onDelete={vi.fn()} />
      </I18nextProvider>
    );
    const checkbox = screen.getByRole("checkbox");
    expect(checkbox).toBeDisabled();
  });

  it("enables toggle for preset rules when canTogglePreset is true", async () => {
    const onToggle = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleCard rule={baseRule} onToggle={onToggle} onDelete={vi.fn()} canTogglePreset />
      </I18nextProvider>
    );
    const checkbox = screen.getByRole("checkbox");
    expect(checkbox).not.toBeDisabled();
    await user.click(checkbox);
    expect(onToggle).toHaveBeenCalledWith("r1");
  });

  it("renders tags after expand", async () => {
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleCard rule={baseRule} onToggle={vi.fn()} onDelete={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.queryByText("astrometric")).not.toBeInTheDocument();
    await user.click(screen.getByText(/Show conditions/i));
    expect(screen.getByText("astrometric")).toBeInTheDocument();
  });

  // regression: ISSUE-42-A -- condition text must use text-text-secondary (WCAG AA ratio ~5.9)
  it("regression_ISSUE42A: condition elements do not use text-text-tertiary", async () => {
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleCard rule={baseRule} onToggle={vi.fn()} onDelete={vi.fn()} />
      </I18nextProvider>
    );
    await user.click(screen.getByText(/Show conditions/i));
    const conditionEl = screen.getByText(/pm_total/).closest("p");
    expect(conditionEl).not.toHaveClass("text-text-tertiary");
    expect(conditionEl).toHaveClass("text-text-secondary");
  });
});
