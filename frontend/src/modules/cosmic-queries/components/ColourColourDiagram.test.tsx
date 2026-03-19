import { describe, it, expect, beforeEach, vi } from "vitest";
import { act } from "@testing-library/react";
import { render, screen } from "@/test/test-utils";
import { useCosmicSelectionStore } from "../store/selectionStore";
import ColourColourDiagram from "./ColourColourDiagram";

describe("ColourColourDiagram", () => {
  beforeEach(() => {
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  it("shows missing bands message for empty data", () => {
    render(<ColourColourDiagram data={[]} interactionMode="pan" />);
    expect(screen.getByText(/cross-match/i)).toBeInTheDocument();
  });

  it("shows missing bands when data lacks required bands", () => {
    const data = [{ source_id: "s1", ra: 10, dec: 20 }];
    render(<ColourColourDiagram data={data} interactionMode="pan" />);
    expect(screen.getByText(/cross-match/i)).toBeInTheDocument();
  });

  it("shows insufficient data when bands exist but colour index is null", () => {
    // Bands exist as keys but values are non-numeric
    const data = [{ source_id: "s1", j_mag: "invalid", h_mag: "bad", k_mag: "nope" }];
    render(<ColourColourDiagram data={data} interactionMode="pan" />);
    expect(screen.getByText(/No sources with valid/i)).toBeInTheDocument();
  });

  it("renders SVG diagram with valid 2MASS data", () => {
    const data = Array.from({ length: 5 }, (_, i) => ({
      source_id: `star-${i}`,
      j_mag: 10 + i * 0.5,
      h_mag: 9.5 + i * 0.3,
      k_mag: 9.0 + i * 0.2,
    }));
    const { container } = render(
      <ColourColourDiagram data={data} interactionMode="pan" />,
    );
    const svg = container.querySelector("svg");
    expect(svg).toBeInTheDocument();
    // Should render circles for each data point
    const circles = container.querySelectorAll("circle");
    expect(circles.length).toBeGreaterThanOrEqual(5);
  });

  it("renders preset buttons for available presets", () => {
    const data = Array.from({ length: 3 }, (_, i) => ({
      source_id: `s${i}`,
      j_mag: 10 + i,
      h_mag: 9 + i,
      k_mag: 8.5 + i,
      phot_bp_mean_mag: 11 + i,
      phot_rp_mean_mag: 10.5 + i,
      phot_g_mean_mag: 10.8 + i,
    }));
    render(<ColourColourDiagram data={data} interactionMode="pan" />);
    // Should show at least the 2MASS preset button
    const buttons = screen.getAllByRole("button");
    expect(buttons.length).toBeGreaterThanOrEqual(1);
  });

  it("highlights selected sources in gold", () => {
    const data = [
      { source_id: "selected-star", j_mag: 10, h_mag: 9, k_mag: 8.5 },
      { source_id: "normal-star", j_mag: 11, h_mag: 10, k_mag: 9.5 },
    ];
    act(() => useCosmicSelectionStore.getState().selectSources(["selected-star"]));
    const { container } = render(
      <ColourColourDiagram data={data} interactionMode="pan" />,
    );
    const circles = container.querySelectorAll("circle");
    const fills = Array.from(circles).map((c) => c.getAttribute("fill"));
    expect(fills).toContain("#ffd700"); // gold = selected
    expect(fills).toContain("#3fb950"); // green = normal
  });

  it("passes onRectangleSelect callback", () => {
    const onSelect = vi.fn();
    const data = [{ source_id: "s1", j_mag: 10, h_mag: 9, k_mag: 8.5 }];
    render(
      <ColourColourDiagram data={data} interactionMode="select" onRectangleSelect={onSelect} />,
    );
    // Component renders without errors in select mode
    expect(screen.queryByText(/missing/i)).not.toBeInTheDocument();
  });
});
