import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import ResultsTab from "./ResultsTab";
import type { QueryResponse } from "@/api/types";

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
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab searchResults={null} crossmatchResults={null} onDetectAnomalies={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText(/run a search/i)).toBeInTheDocument();
  });

  it("renders count summary with catalog name", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab searchResults={mockResponse} crossmatchResults={null} onDetectAnomalies={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText(/2 results from gaia/)).toBeInTheDocument();
  });

  it("renders the results table with data", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab searchResults={mockResponse} crossmatchResults={null} onDetectAnomalies={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText("ra")).toBeInTheDocument();
    expect(screen.getByText("83.63")).toBeInTheDocument();
  });

  it("has export CSV and detect anomalies buttons", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab searchResults={mockResponse} crossmatchResults={null} onDetectAnomalies={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByRole("button", { name: /export csv/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /detect anomalies/i })).toBeInTheDocument();
  });

  it("calls onDetectAnomalies with data when button clicked", async () => {
    const onDetect = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab searchResults={mockResponse} crossmatchResults={null} onDetectAnomalies={onDetect} />
      </I18nextProvider>
    );
    await user.click(screen.getByRole("button", { name: /detect anomalies/i }));
    expect(onDetect).toHaveBeenCalledWith(mockResponse.data);
  });
});
