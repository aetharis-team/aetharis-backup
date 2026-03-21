import { describe, it, expect, vi, beforeEach } from "vitest";
import { act } from "@testing-library/react";
import { render, screen } from "@/test/test-utils";
import { useCosmicSelectionStore } from "../store/selectionStore";
import DiagramTab from "./DiagramTab";
import { computeAbsoluteMag } from "../utils/astronomyUtils";

vi.mock("../data/hr-reference.json", () => ({
  default: {
    grid: [[0.5, 0.2], [0.1, 0.8]],
    xRange: [-0.5, 2.0],
    yRange: [-2, 14],
  },
}));

vi.mock("@/api/client", () => ({
  apiClient: {
    post: vi.fn().mockRejectedValue(new Error("mock")),
  },
}));

describe("DiagramTab", () => {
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
      <DiagramTab searchResults={null} crossmatchResults={null} anomalyResult={null} />,
    );
    expect(screen.getByText(/run a gaia query/i)).toBeInTheDocument();
  });

  it("renders diagram sub-tabs when data is provided", () => {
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
    );
    // Sub-tabs from ExploreDiagramPanel should be visible
    expect(screen.getByText("HR")).toBeInTheDocument();
    expect(screen.getByText("SED")).toBeInTheDocument();
  });

  it("renders source picker with available sources", () => {
    const results = {
      success: true,
      count: 2,
      data: [
        { source_id: "star-1", phot_g_mean_mag: 10.0, parallax: 50, bp_rp: 0.5 },
        { source_id: "star-2", phot_g_mean_mag: 12.0, parallax: 20, bp_rp: 1.2 },
      ],
    };
    render(
      <DiagramTab searchResults={results} crossmatchResults={null} anomalyResult={null} />,
    );
    const select = screen.getByRole("combobox");
    expect(select).toBeInTheDocument();
    // Options should include the two sources + the placeholder
    const options = select.querySelectorAll("option");
    expect(options.length).toBe(3); // placeholder + 2 sources
  });

  it("updates focused source when picker changes", () => {
    const results = {
      success: true,
      count: 1,
      data: [{ source_id: "star-42", phot_g_mean_mag: 10.0, parallax: 50, bp_rp: 0.5 }],
    };
    render(
      <DiagramTab searchResults={results} crossmatchResults={null} anomalyResult={null} />,
    );
    const select = screen.getByRole("combobox") as HTMLSelectElement;
    act(() => {
      select.value = "star-42";
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    expect(useCosmicSelectionStore.getState().focusedSourceId).toBe("star-42");
  });

  it("prefers crossmatchResults over searchResults", () => {
    const search = { success: true, count: 1, data: [{ source_id: "s1" }] };
    const crossmatch = {
      success: true,
      count: 1,
      data: [{ source_id: "x1", phot_g_mean_mag: 10, parallax: 50, bp_rp: 0.5 }],
    };
    render(
      <DiagramTab searchResults={search} crossmatchResults={crossmatch} anomalyResult={null} />,
    );
    const select = screen.getByRole("combobox");
    const options = select.querySelectorAll("option");
    // Should show crossmatch source (x1), not search source (s1)
    expect(options[1]?.textContent).toContain("x1");
  });
});

describe("computeAbsoluteMag", () => {
  it("computes known values", () => {
    const result = computeAbsoluteMag(5.0, 100);
    expect(result).toBeCloseTo(5.0, 1);
  });

  it("computes for distant star", () => {
    const result = computeAbsoluteMag(10.0, 10);
    expect(result).toBeCloseTo(5.0, 1);
  });
});
