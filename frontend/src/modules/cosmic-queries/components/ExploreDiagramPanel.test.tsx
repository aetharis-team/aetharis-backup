import { describe, it, expect, beforeEach, vi } from "vitest";
import { act } from "@testing-library/react";
import { render, screen } from "@/test/test-utils";
import { useCosmicSelectionStore } from "../store/selectionStore";
import ExploreDiagramPanel from "./ExploreDiagramPanel";

// Mock HRDiagram (lazy loaded, uses visx Zoom which needs SVG)
vi.mock("./HRDiagram", () => ({
  default: (props: { queryPoints: unknown[] }) => (
    <div data-testid="hr-diagram-mock">{(props.queryPoints as unknown[]).length} points</div>
  ),
}));

describe("ExploreDiagramPanel", () => {
  beforeEach(() => {
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  it("shows empty state when no results", () => {
    render(
      <ExploreDiagramPanel
        searchResults={null}
        crossmatchResults={null}
        anomalyResult={null}
      />,
    );
    expect(screen.getByText(/Run a Gaia query/i)).toBeInTheDocument();
  });

  it("shows empty state when results have no data", () => {
    const results = { success: true, count: 0, total_fetched: 0, is_truncated: false, has_more: false, data: [] };
    render(
      <ExploreDiagramPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
      />,
    );
    expect(screen.getByText(/Run a Gaia query/i)).toBeInTheDocument();
  });

  it("shows insufficient data when no valid HR points", () => {
    const results = {
      success: true,
      count: 2,
      total_fetched: 2,
      is_truncated: false,
      has_more: false,
      data: [
        { source_id: "s1", ra: 10, dec: 20 },
        { source_id: "s2", ra: 11, dec: 21 },
      ],
    };
    render(
      <ExploreDiagramPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
      />,
    );
    expect(screen.getByText(/No sources with valid/i)).toBeInTheDocument();
  });

  it("renders HR diagram with valid Gaia data", async () => {
    const results = {
      success: true,
      count: 3,
      total_fetched: 3,
      is_truncated: false,
      has_more: false,
      data: [
        { source_id: "s1", phot_g_mean_mag: 12.5, parallax: 5.0, bp_rp: 1.2 },
        { source_id: "s2", phot_g_mean_mag: 10.0, parallax: 10.0, bp_rp: 0.8 },
        { source_id: "s3", phot_g_mean_mag: 14.0, parallax: 2.0, bp_rp: 2.5 },
      ],
    };
    render(
      <ExploreDiagramPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
      />,
    );
    // HR diagram mock should render with 3 points
    expect(await screen.findByTestId("hr-diagram-mock")).toBeInTheDocument();
    expect(screen.getByText(/3 points/)).toBeInTheDocument();
  });

  it("computes bp_rp from individual magnitudes when not provided", async () => {
    const results = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [
        { source_id: "s1", phot_g_mean_mag: 12.5, parallax: 5.0, phot_bp_mean_mag: 13.5, phot_rp_mean_mag: 11.5 },
      ],
    };
    render(
      <ExploreDiagramPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
      />,
    );
    expect(await screen.findByText(/1 points/)).toBeInTheDocument();
  });

  it("renders diagram tab buttons", () => {
    const results = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "s1", phot_g_mean_mag: 12.5, parallax: 5.0, bp_rp: 1.0 }],
    };
    render(
      <ExploreDiagramPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
      />,
    );
    // Should have HR, Colour-Colour, Histogram, SED tabs
    const buttons = screen.getAllByRole("button");
    expect(buttons.length).toBeGreaterThanOrEqual(4);
  });

  it("renders pan/select mode toggle", () => {
    const results = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "s1", phot_g_mean_mag: 12.5, parallax: 5.0, bp_rp: 1.0 }],
    };
    render(
      <ExploreDiagramPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
      />,
    );
    expect(screen.getByRole("button", { name: /Pan/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Select$/i })).toBeInTheDocument();
  });

  it("shows plotted/total count", async () => {
    const results = {
      success: true,
      count: 5,
      total_fetched: 5,
      is_truncated: false,
      has_more: false,
      data: [
        { source_id: "s1", phot_g_mean_mag: 12.5, parallax: 5.0, bp_rp: 1.2 },
        { source_id: "s2", phot_g_mean_mag: 10.0, parallax: 10.0, bp_rp: 0.8 },
        { source_id: "s3", ra: 10, dec: 20 }, // no HR data
        { source_id: "s4", phot_g_mean_mag: 9.0, parallax: -1.0, bp_rp: 0.5 }, // negative parallax
        { source_id: "s5", phot_g_mean_mag: 14.0, parallax: 2.0, bp_rp: 2.5 },
      ],
    };
    render(
      <ExploreDiagramPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
      />,
    );
    // 3 out of 5 have valid HR data
    expect(await screen.findByText(/3\/5/)).toBeInTheDocument();
  });

  it("maps anomaly severity from anomaly result", async () => {
    const results = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "star-1", phot_g_mean_mag: 12, parallax: 5, bp_rp: 1 }],
    };
    const anomalyResult = {
      success: true,
      total_sources: 1,
      sources_with_anomalies: 1,
      total_anomalies: 1,
      anomaly_rate: 1.0,
      by_type: {},
      by_severity: { high: 1 },
      top_anomalies: [],
      source_anomalies: { "star-1": { severity: "high" } },
    };
    render(
      <ExploreDiagramPanel
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={anomalyResult}
      />,
    );
    expect(await screen.findByTestId("hr-diagram-mock")).toBeInTheDocument();
  });
});
