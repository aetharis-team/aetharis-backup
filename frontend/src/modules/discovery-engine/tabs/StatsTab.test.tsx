import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import StatsTab from "./StatsTab";

const mockUseStats = vi.fn();

vi.mock("../api", () => ({
  useStats: () => mockUseStats(),
}));

describe("StatsTab", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders stat cards with data", () => {
    mockUseStats.mockReturnValue({
      data: {
        total: 42,
        by_status: { new: 20, reviewed: 15, archived: 5, false_positive: 2 },
        avg_score: 67.3,
        rules: { total: 8, enabled: 6 },
      },
      isLoading: false,
    });
    render(<StatsTab />);
    expect(screen.getByText("42")).toBeInTheDocument();
    expect(screen.getByText(/67\.3/)).toBeInTheDocument();
  });

  it("renders rule stats", () => {
    mockUseStats.mockReturnValue({
      data: {
        total: 10,
        by_status: { new: 5, reviewed: 3, archived: 2 },
        avg_score: 55.0,
        rules: { total: 8, enabled: 6 },
      },
      isLoading: false,
    });
    render(<StatsTab />);
    expect(screen.getByText(/8/)).toBeInTheDocument();
    expect(screen.getByText(/6 enabled/i)).toBeInTheDocument();
  });

  it("shows loading spinner during loading", () => {
    mockUseStats.mockReturnValue({ data: undefined, isLoading: true });
    render(<StatsTab />);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("shows empty state when no stats", () => {
    mockUseStats.mockReturnValue({ data: undefined, isLoading: false });
    render(<StatsTab />);
    expect(screen.getByText(/no statistics/i)).toBeInTheDocument();
  });
});
