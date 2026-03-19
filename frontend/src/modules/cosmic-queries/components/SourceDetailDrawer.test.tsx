import { describe, it, expect, beforeEach } from "vitest";
import { act } from "@testing-library/react";
import { render, screen } from "@/test/test-utils";
import { useCosmicSelectionStore } from "../store/selectionStore";
import SourceDetailDrawer from "./SourceDetailDrawer";

describe("SourceDetailDrawer", () => {
  beforeEach(() => {
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  const sampleData = [
    {
      source_id: "star-1",
      ra: 83.82,
      dec: -5.39,
      phot_g_mean_mag: 12.5,
      teff: 5500,
      parallax: 2.3,
    },
    {
      source_id: "star-2",
      ra: 90.0,
      dec: 10.0,
      phot_g_mean_mag: 11.0,
    },
  ];

  it("renders nothing when no source is focused", () => {
    const { container } = render(
      <SourceDetailDrawer data={sampleData} anomalyMap={null} />,
    );
    // AnimatePresence renders nothing when no children
    expect(container.querySelector("[class*='fixed']")).not.toBeInTheDocument();
  });

  it("renders drawer with source details when focused", () => {
    act(() => useCosmicSelectionStore.getState().focusSource("star-1"));
    render(<SourceDetailDrawer data={sampleData} anomalyMap={null} />);
    expect(screen.getByText("star-1")).toBeInTheDocument();
    // Should show coordinates
    expect(screen.getByText("ra")).toBeInTheDocument();
    expect(screen.getByText("dec")).toBeInTheDocument();
  });

  it("categorizes magnitudes separately from other fields", () => {
    act(() => useCosmicSelectionStore.getState().focusSource("star-1"));
    render(<SourceDetailDrawer data={sampleData} anomalyMap={null} />);
    expect(screen.getByText("phot_g_mean_mag")).toBeInTheDocument();
    expect(screen.getByText("teff")).toBeInTheDocument();
  });

  it("shows anomaly info when available", () => {
    const anomalyMap = new Map([
      ["star-1", { score: 0.87, severity: "high" as const, anomaly_count: 2 }],
    ]);
    act(() => useCosmicSelectionStore.getState().focusSource("star-1"));
    render(<SourceDetailDrawer data={sampleData} anomalyMap={anomalyMap} />);
    expect(screen.getByText(/0.87/)).toBeInTheDocument();
  });

  it("renders close button", () => {
    act(() => useCosmicSelectionStore.getState().focusSource("star-1"));
    render(<SourceDetailDrawer data={sampleData} anomalyMap={null} />);
    const closeButtons = screen.getAllByRole("button");
    expect(closeButtons.length).toBeGreaterThanOrEqual(1);
  });
});
