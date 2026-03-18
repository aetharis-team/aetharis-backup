import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import DiagramTab from "./DiagramTab";
import { computeAbsoluteMag } from "../utils/astronomyUtils";

vi.mock("../hooks/useHRReferenceData", () => ({
  useHRReferenceData: () => ({
    data: {
      grid: [[0.5, 0.2], [0.1, 0.8]],
      xRange: [-0.5, 2.0] as [number, number],
      yRange: [-2, 14] as [number, number],
    },
    isLoading: false,
  }),
}));

function createWrapper() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <I18nextProvider i18n={testI18n}>
        <QueryClientProvider client={qc}>{children}</QueryClientProvider>
      </I18nextProvider>
    );
  };
}

describe("DiagramTab", () => {
  it("shows empty state when no results", () => {
    render(
      <DiagramTab searchResults={null} crossmatchResults={null} anomalyResult={null} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByText(/run a gaia query/i)).toBeInTheDocument();
  });

  it("shows insufficient data when no valid parallax/bp_rp", () => {
    const results = {
      success: true,
      count: 2,
      data: [
        { source_id: "1", phot_g_mean_mag: 10.0, parallax: -1 },
        { source_id: "2", phot_g_mean_mag: 11.0 },
      ],
    };
    render(
      <DiagramTab searchResults={results} crossmatchResults={null} anomalyResult={null} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByText(/no sources with valid parallax/i)).toBeInTheDocument();
  });

  it("renders HRDiagram when data is valid", () => {
    const results = {
      success: true,
      count: 2,
      data: [
        { source_id: "1", phot_g_mean_mag: 10.0, parallax: 50, bp_rp: 0.5 },
        { source_id: "2", phot_g_mean_mag: 12.0, parallax: 20, bp_rp: 1.2 },
      ],
    };
    render(
      <DiagramTab searchResults={results} crossmatchResults={null} anomalyResult={null} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByText(/hr diagram/i)).toBeInTheDocument();
    expect(screen.getByText(/2\/2 sources plotted/i)).toBeInTheDocument();
  });

  it("shows data quality indicator with filtered sources", () => {
    const results = {
      success: true,
      count: 3,
      data: [
        { source_id: "1", phot_g_mean_mag: 10.0, parallax: 50, bp_rp: 0.5 },
        { source_id: "2", phot_g_mean_mag: 12.0, parallax: -1, bp_rp: 1.2 }, // invalid parallax
        { source_id: "3", phot_g_mean_mag: 11.0, parallax: 30, bp_rp: 0.8 },
      ],
    };
    render(
      <DiagramTab searchResults={results} crossmatchResults={null} anomalyResult={null} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByText(/2\/3 sources plotted/i)).toBeInTheDocument();
  });
});

describe("computeAbsoluteMag", () => {
  it("computes known values", () => {
    // Sun: apparent V~-26.74, parallax=1000 mas -> abs_mag=-26.74 (but that's parallax in arcsec)
    // For parallax=100 mas (10 pc): M = m - 5*log10(10) + 5 = m - 5 + 5 = m
    const result = computeAbsoluteMag(5.0, 100);
    expect(result).toBeCloseTo(5.0, 1);
  });

  it("computes for distant star", () => {
    // parallax=10 mas (100 pc): M = m - 5*log10(100) + 5 = m - 10 + 5 = m - 5
    const result = computeAbsoluteMag(10.0, 10);
    expect(result).toBeCloseTo(5.0, 1);
  });
});
