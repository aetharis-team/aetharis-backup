import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ResultsTab from "./ResultsTab";
import type { QueryResponse } from "../types";

const mockResponse: QueryResponse = {
  success: true,
  count: 2,
  data: [
    { ra: 83.63, dec: 22.01, mag: 5.2 },
    { ra: 10.68, dec: 41.27, mag: 3.4 },
  ],
  catalog: "gaia",
};

describe("ResultsTab", () => {
  it("shows placeholder when no results", () => {
    render(<ResultsTab queryResults={null} onDetectAnomalies={vi.fn()} />);
    expect(screen.getByText(/run a search/i)).toBeInTheDocument();
  });

  it("renders count summary with catalog name", () => {
    render(<ResultsTab queryResults={mockResponse} onDetectAnomalies={vi.fn()} />);
    expect(screen.getByText(/2 results from gaia/)).toBeInTheDocument();
  });

  it("renders the results table with data", () => {
    render(<ResultsTab queryResults={mockResponse} onDetectAnomalies={vi.fn()} />);
    expect(screen.getByText("ra")).toBeInTheDocument();
    expect(screen.getByText("83.63")).toBeInTheDocument();
  });

  it("has export CSV and detect anomalies buttons", () => {
    render(<ResultsTab queryResults={mockResponse} onDetectAnomalies={vi.fn()} />);
    expect(screen.getByRole("button", { name: /export csv/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /detect anomalies/i })).toBeInTheDocument();
  });

  it("calls onDetectAnomalies with data when button clicked", async () => {
    const onDetect = vi.fn();
    const user = userEvent.setup();
    render(<ResultsTab queryResults={mockResponse} onDetectAnomalies={onDetect} />);
    await user.click(screen.getByRole("button", { name: /detect anomalies/i }));
    expect(onDetect).toHaveBeenCalledWith(mockResponse.data);
  });
});
