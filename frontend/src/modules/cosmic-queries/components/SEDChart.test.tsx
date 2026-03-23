import { describe, it, expect, beforeEach, vi } from "vitest";
import { act } from "@testing-library/react";
import { render, screen } from "@/test/test-utils";
import { useCosmicSelectionStore } from "../store/selectionStore";
import SEDChart from "./SEDChart";

// Mock apiClient to avoid real HTTP calls
vi.mock("@/api/client", () => ({
  apiClient: {
    post: vi.fn().mockRejectedValue(new Error("mock")),
  },
}));

const mockUseSED = vi.fn();

vi.mock("../hooks", () => ({
  useSED: () => mockUseSED(),
}));

describe("SEDChart", () => {
  beforeEach(() => {
    mockUseSED.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      isError: false,
      error: null,
      data: undefined,
    });
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  it("shows click-to-view message when no source is focused", () => {
    render(<SEDChart data={[]} />);
    expect(screen.getByText(/click a source/i)).toBeInTheDocument();
  });

  it("shows needs-crossmatch when focused source has < 2 magnitudes", () => {
    const data = [{ source_id: "s1", ra: 10, dec: 20, phot_g_mean_mag: 12.5 }];
    act(() => useCosmicSelectionStore.getState().focusSource("s1"));
    render(<SEDChart data={data} />);
    expect(screen.getByText(/cross-match/i)).toBeInTheDocument();
  });

  it("renders SVG with SED points for source with multiple magnitudes", () => {
    const data = [
      {
        source_id: "star-42",
        phot_g_mean_mag: 12.5,
        phot_bp_mean_mag: 13.1,
        phot_rp_mean_mag: 11.9,
        j_mag: 10.2,
        h_mag: 9.8,
        k_mag: 9.5,
      },
    ];
    act(() => useCosmicSelectionStore.getState().focusSource("star-42"));
    const { container } = render(<SEDChart data={data} />);
    const svg = container.querySelector("svg");
    expect(svg).toBeInTheDocument();
    // Should render circles for SED data points
    const circles = container.querySelectorAll("circle");
    expect(circles.length).toBeGreaterThanOrEqual(3);
  });

  it("shows source ID label when focused", () => {
    const data = [
      {
        source_id: "Gaia-999",
        phot_g_mean_mag: 10,
        phot_bp_mean_mag: 11,
        j_mag: 8,
      },
    ];
    act(() => useCosmicSelectionStore.getState().focusSource("Gaia-999"));
    render(<SEDChart data={data} />);
    expect(screen.getByText(/Gaia-999/)).toBeInTheDocument();
  });

  it("renders fetch blackbody button", () => {
    const data = [
      {
        source_id: "s1",
        phot_g_mean_mag: 10,
        phot_bp_mean_mag: 11,
        j_mag: 8,
      },
    ];
    act(() => useCosmicSelectionStore.getState().focusSource("s1"));
    render(<SEDChart data={data} />);
    expect(screen.getByText(/blackbody/i)).toBeInTheDocument();
  });

  it("shows error alert when SED mutation fails", () => {
    const data = [
      { source_id: "s1", phot_g_mean_mag: 10, phot_bp_mean_mag: 11, j_mag: 8 },
    ];
    act(() => useCosmicSelectionStore.getState().focusSource("s1"));
    mockUseSED.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      isError: true,
      error: new Error("SED computation failed"),
      data: undefined,
    });
    render(<SEDChart data={data} />);
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/SED computation failed/);
  });
});
