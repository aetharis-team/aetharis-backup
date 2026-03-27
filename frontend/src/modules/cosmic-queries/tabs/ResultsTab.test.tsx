import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { testI18n } from "@/test/test-utils";
import ResultsTab from "./ResultsTab";
import type { QueryResponse } from "@/api/types";

const mockResponse: QueryResponse = {
  success: true,
  count: 2,
  total_fetched: 2,
  is_truncated: false,
  has_more: false,
  data: [
    { ra: 83.63, dec: 22.01, mag: 5.2 },
    { ra: 10.68, dec: 41.27, mag: 3.4 },
  ],
  catalog: "gaia",
};

function renderWithProviders(ui: React.ReactElement) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <I18nextProvider i18n={testI18n}>
        {ui}
      </I18nextProvider>
    </QueryClientProvider>
  );
}

describe("ResultsTab", () => {
  it("shows placeholder when no results", () => {
    renderWithProviders(
      <ResultsTab searchResults={null} crossmatchResults={null} onDetectAnomalies={vi.fn()} />
    );
    expect(screen.getByText(/run a search/i)).toBeInTheDocument();
  });

  it("renders count summary with catalog name", () => {
    renderWithProviders(
      <ResultsTab searchResults={mockResponse} crossmatchResults={null} onDetectAnomalies={vi.fn()} />
    );
    expect(screen.getByText(/2 results from gaia/)).toBeInTheDocument();
  });

  it("renders the results table with data", () => {
    renderWithProviders(
      <ResultsTab searchResults={mockResponse} crossmatchResults={null} onDetectAnomalies={vi.fn()} />
    );
    expect(screen.getByText("ra")).toBeInTheDocument();
    expect(screen.getByText("83.63")).toBeInTheDocument();
  });

  it("has export CSV, export VOTable, and detect anomalies buttons", () => {
    renderWithProviders(
      <ResultsTab searchResults={mockResponse} crossmatchResults={null} onDetectAnomalies={vi.fn()} />
    );
    expect(screen.getByRole("button", { name: /export csv/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /export votable/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /detect anomalies/i })).toBeInTheDocument();
  });

  it("calls onDetectAnomalies with data when button clicked", async () => {
    const onDetect = vi.fn();
    const user = userEvent.setup();
    renderWithProviders(
      <ResultsTab searchResults={mockResponse} crossmatchResults={null} onDetectAnomalies={onDetect} />
    );
    await user.click(screen.getByRole("button", { name: /detect anomalies/i }));
    expect(onDetect).toHaveBeenCalledWith(mockResponse.data);
  });
});
