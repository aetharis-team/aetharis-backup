import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import WindowsTab from "./WindowsTab";
import type { OptimalWindowSchema } from "@/api/types";

const mockWindows: OptimalWindowSchema[] = [
  {
    window_datetime: "2026-02-14T06:00:00Z",
    window_hour_utc: 6,
    day_offset: 0,
    day_label: "Today",
    hours_from_now: 2,
    risk_score: 25.0,
    risk_level: "Low",
    recommendation: "optimal",
    is_best: true,
    rank: 1,
  },
  {
    window_datetime: "2026-02-14T14:00:00Z",
    window_hour_utc: 14,
    day_offset: 0,
    day_label: "Today",
    hours_from_now: 10,
    risk_score: 35.0,
    risk_level: "Medium",
    recommendation: "preferred",
    is_best: false,
    rank: 2,
  },
  {
    window_datetime: "2026-02-15T08:00:00Z",
    window_hour_utc: 8,
    day_offset: 1,
    day_label: "Tomorrow",
    hours_from_now: 28,
    risk_score: 45.0,
    risk_level: "Medium",
    recommendation: "acceptable",
    is_best: false,
    rank: 3,
  },
];

describe("WindowsTab", () => {
  it("renders empty state when no windows", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <WindowsTab windows={[]} />
      </I18nextProvider>
    );
    expect(screen.getByText(/No launch windows available/)).toBeInTheDocument();
  });

  it("renders windows grouped by day_label", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <WindowsTab windows={mockWindows} />
      </I18nextProvider>
    );
    expect(screen.getByText("Today")).toBeInTheDocument();
    expect(screen.getByText("Tomorrow")).toBeInTheDocument();
  });

  it("renders window details with hour, score and badges", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <WindowsTab windows={mockWindows} />
      </I18nextProvider>
    );
    expect(screen.getByText("06:00 UTC")).toBeInTheDocument();
    expect(screen.getByText("14:00 UTC")).toBeInTheDocument();
    expect(screen.getByText("Score: 25.0")).toBeInTheDocument();
    expect(screen.getByText("optimal")).toBeInTheDocument();
    expect(screen.getByText("preferred")).toBeInTheDocument();
    expect(screen.getByText("acceptable")).toBeInTheDocument();
  });

  it("marks best window with Best label", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <WindowsTab windows={mockWindows} />
      </I18nextProvider>
    );
    expect(screen.getByText("Best")).toBeInTheDocument();
  });
});
