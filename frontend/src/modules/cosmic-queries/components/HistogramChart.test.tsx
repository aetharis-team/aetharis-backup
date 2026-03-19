import { describe, it, expect, beforeEach } from "vitest";
import { act } from "@testing-library/react";
import { render, screen } from "@/test/test-utils";
import { useCosmicSelectionStore } from "../store/selectionStore";
import HistogramChart from "./HistogramChart";

describe("HistogramChart", () => {
  beforeEach(() => {
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  it("shows insufficient data message for empty data", () => {
    render(<HistogramChart data={[]} />);
    expect(screen.getByText(/No sources with valid/i)).toBeInTheDocument();
  });

  it("shows insufficient data message for non-numeric data", () => {
    const data = [{ source_id: "s1", name: "Alpha Centauri" }];
    render(<HistogramChart data={data} />);
    expect(screen.getByText(/No sources with valid/i)).toBeInTheDocument();
  });

  it("renders SVG with bars for numeric data", () => {
    const data = Array.from({ length: 20 }, (_, i) => ({
      source_id: `s${i}`,
      phot_g_mean_mag: 10 + Math.random() * 5,
      parallax: 1 + Math.random() * 10,
    }));
    const { container } = render(<HistogramChart data={data} />);
    const svg = container.querySelector("svg");
    expect(svg).toBeInTheDocument();
  });

  it("renders column selector for numeric columns", () => {
    const data = [
      { source_id: "s1", phot_g_mean_mag: 12.5, parallax: 2.3 },
      { source_id: "s2", phot_g_mean_mag: 11.0, parallax: 5.1 },
    ];
    render(<HistogramChart data={data} />);
    const select = screen.getByRole("combobox");
    expect(select).toBeInTheDocument();
  });

  it("renders stats summary (median, std, min, max)", () => {
    const data = Array.from({ length: 10 }, (_, i) => ({
      source_id: `s${i}`,
      value: i * 2.5,
    }));
    render(<HistogramChart data={data} />);
    expect(screen.getByText(/med:/)).toBeInTheDocument();
    expect(screen.getByText(/std:/)).toBeInTheDocument();
    expect(screen.getByText(/min:/)).toBeInTheDocument();
    expect(screen.getByText(/max:/)).toBeInTheDocument();
  });

  it("renders KDE checkbox (checked by default)", () => {
    const data = [
      { source_id: "s1", value: 1.0 },
      { source_id: "s2", value: 2.0 },
    ];
    render(<HistogramChart data={data} />);
    const checkbox = screen.getByRole("checkbox");
    expect(checkbox).toBeChecked();
  });

  it("renders bins slider", () => {
    const data = [
      { source_id: "s1", value: 1.0 },
      { source_id: "s2", value: 2.0 },
    ];
    render(<HistogramChart data={data} />);
    const slider = screen.getByRole("slider");
    expect(slider).toBeInTheDocument();
  });

  it("renders KDE overlay path with enough data", () => {
    // KDE needs at least 2 distinct values to draw a path
    const data = Array.from({ length: 50 }, (_, i) => ({
      source_id: `s${i}`,
      magnitude: 8 + Math.sin(i) * 3,
    }));
    const { container } = render(<HistogramChart data={data} />);
    // KDE draws a <path> element
    const paths = container.querySelectorAll("path");
    expect(paths.length).toBeGreaterThanOrEqual(1);
  });

  it("handles single-value binning edge case", () => {
    // All values identical -> single bin
    const data = Array.from({ length: 5 }, (_, i) => ({
      source_id: `s${i}`,
      constant: 42,
    }));
    const { container } = render(<HistogramChart data={data} />);
    const svg = container.querySelector("svg");
    expect(svg).toBeInTheDocument();
  });

  it("renders selected-data bars when selection is active", () => {
    const data = [
      { source_id: "s1", value: 1.0 },
      { source_id: "s2", value: 2.0 },
      { source_id: "s3", value: 3.0 },
    ];
    act(() => useCosmicSelectionStore.getState().selectSources(["s1", "s2"]));
    const { container } = render(<HistogramChart data={data} />);
    const svg = container.querySelector("svg");
    expect(svg).toBeInTheDocument();
  });
});
