import { describe, it, expect, vi, beforeEach } from "vitest";
import { act } from "@testing-library/react";
import { render, screen } from "@/test/test-utils";
import { useCosmicSelectionStore } from "../store/selectionStore";
import ExploreLeftPanel from "./ExploreLeftPanel";

// Mock heavy child components that have external deps (aladin-lite, jspdf)
vi.mock("./SkyViewPanel", () => ({
  default: () => <div data-testid="sky-view-mock">SkyView</div>,
}));
vi.mock("./PDFExportButton", () => ({
  default: () => <button data-testid="pdf-export-mock">PDF</button>,
}));
vi.mock("./SourceDetailDrawer", () => ({
  default: () => <div data-testid="drawer-mock" />,
}));

describe("ExploreLeftPanel", () => {
  const mockDetect = vi.fn();

  beforeEach(() => {
    mockDetect.mockClear();
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  it("shows empty state when no query results", () => {
    render(
      <ExploreLeftPanel
        searchResults={null}
        crossmatchResults={null}
        anomalyResult={null}
        onDetectAnomalies={mockDetect}
      />,
    );
    expect(screen.getByText(/Run a/i)).toBeInTheDocument();
  });

  it("renders result count with search results", () => {
    const results = {
      success: true,
      count: 42,
      total_fetched: 42,
      is_truncated: false,
      has_more: false,
      data: Array.from({ length: 42 }, (_, i) => ({
        source_id: `s${i}`,
        ra: 83 + i * 0.01,
        dec: -5 + i * 0.01,
      })),
      catalog: "Gaia DR3",
    };
    render(
      <ExploreLeftPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
        onDetectAnomalies={mockDetect}
      />,
    );
    expect(screen.getByText(/42/)).toBeInTheDocument();
    expect(screen.getByText(/Gaia DR3/)).toBeInTheDocument();
  });

  it("prefers crossmatch results over search results", () => {
    const search = { success: true, count: 10, total_fetched: 10, is_truncated: false, has_more: false, data: [], catalog: "Gaia" };
    const crossmatch = {
      success: true,
      count: 5,
      total_fetched: 5,
      is_truncated: false,
      has_more: false,
      data: [
        { source_id: "x1", ra: 10, dec: 20 },
        { source_id: "x2", ra: 11, dec: 21 },
      ],
      catalog: "Crossmatch",
    };
    render(
      <ExploreLeftPanel
        searchResults={search}
        crossmatchResults={crossmatch}
        anomalyResult={null}
        onDetectAnomalies={mockDetect}
      />,
    );
    expect(screen.getByText(/5 results/)).toBeInTheDocument();
  });

  it("renders SkyView, table, and action buttons", () => {
    const results = {
      success: true,
      count: 2,
      total_fetched: 2,
      is_truncated: false,
      has_more: false,
      data: [
        { source_id: "s1", ra: 83.82, dec: -5.39 },
        { source_id: "s2", ra: 83.85, dec: -5.40 },
      ],
    };
    render(
      <ExploreLeftPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
        onDetectAnomalies={mockDetect}
      />,
    );
    expect(screen.getByTestId("sky-view-mock")).toBeInTheDocument();
    expect(screen.getByTestId("pdf-export-mock")).toBeInTheDocument();
  });

  it("filters table data when selection is active", () => {
    const results = {
      success: true,
      count: 3,
      total_fetched: 3,
      is_truncated: false,
      has_more: false,
      data: [
        { source_id: "s1", ra: 10, dec: 20 },
        { source_id: "s2", ra: 11, dec: 21 },
        { source_id: "s3", ra: 12, dec: 22 },
      ],
    };
    act(() => useCosmicSelectionStore.getState().selectSources(["s1", "s3"]));
    render(
      <ExploreLeftPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
        onDetectAnomalies={mockDetect}
      />,
    );
    // Should show selection count indicator
    expect(screen.getByText(/2\/3/)).toBeInTheDocument();
  });

  it("builds anomaly map from anomaly result", () => {
    const results = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "star-1", ra: 10, dec: 20 }],
    };
    const anomalyResult = {
      success: true,
      total_sources: 1,
      sources_with_anomalies: 1,
      total_anomalies: 2,
      anomaly_rate: 1.0,
      by_type: { photometric: 2 },
      by_severity: { high: 1, medium: 1 },
      top_anomalies: [],
      source_anomalies: {
        "star-1": { score: 0.9, severity: "high", anomaly_count: 2 },
      },
    };
    render(
      <ExploreLeftPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={anomalyResult}
        onDetectAnomalies={mockDetect}
      />,
    );
    // Renders without errors with anomaly data
    expect(screen.getByTestId("sky-view-mock")).toBeInTheDocument();
  });

  it("handles sources with string coordinate values", () => {
    const results = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "s1", RA: "83.82", Dec: "-5.39" }],
    };
    render(
      <ExploreLeftPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
        onDetectAnomalies={mockDetect}
      />,
    );
    expect(screen.getByTestId("sky-view-mock")).toBeInTheDocument();
  });
});
