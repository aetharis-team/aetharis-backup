import { describe, it, expect, vi, beforeEach } from "vitest";
import { act } from "@testing-library/react";
import { render, screen } from "@/test/test-utils";
import { useCosmicSelectionStore } from "../store/selectionStore";
import ExploreTab from "./ExploreTab";

// Mock heavy children
vi.mock("../components/ExploreLeftPanel", () => ({
  default: () => <div data-testid="left-panel-mock">Left</div>,
}));
vi.mock("../components/ExploreDiagramPanel", () => ({
  default: () => <div data-testid="diagram-panel-mock">Right</div>,
}));

describe("ExploreTab", () => {
  const mockDetect = vi.fn();

  beforeEach(() => {
    mockDetect.mockClear();
    localStorage.clear();
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  it("shows empty state when no results", () => {
    render(
      <ExploreTab
        searchResults={null}
        crossmatchResults={null}
        anomalyResult={null}
        onDetectAnomalies={mockDetect}
      />,
    );
    expect(screen.getByText(/Run a search to see results/i)).toBeInTheDocument();
  });

  it("renders split panels with results", () => {
    const results = {
      success: true,
      count: 2,
      total_fetched: 2,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "s1" }, { source_id: "s2" }],
    };
    render(
      <ExploreTab
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
        onDetectAnomalies={mockDetect}
      />,
    );
    expect(screen.getByTestId("left-panel-mock")).toBeInTheDocument();
    expect(screen.getByTestId("diagram-panel-mock")).toBeInTheDocument();
  });

  it("renders resize separator", () => {
    const results = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "s1" }],
    };
    render(
      <ExploreTab
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
        onDetectAnomalies={mockDetect}
      />,
    );
    expect(screen.getByRole("separator")).toBeInTheDocument();
  });

  it("renders SelectionIndicator component", () => {
    const results = {
      success: true,
      count: 3,
      total_fetched: 3,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "s1" }, { source_id: "s2" }, { source_id: "s3" }],
    };
    act(() => useCosmicSelectionStore.getState().selectSources(["s1"]));
    render(
      <ExploreTab
        searchResults={results}
        crossmatchResults={null}
        anomalyResult={null}
        onDetectAnomalies={mockDetect}
      />,
    );
    // SelectionIndicator should show "1 sources selected (of 3)"
    expect(screen.getByText(/1 sources selected/i)).toBeInTheDocument();
  });
});
