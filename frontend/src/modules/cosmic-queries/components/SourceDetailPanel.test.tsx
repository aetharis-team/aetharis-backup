import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@/test/test-utils";
import SourceDetailPanel from "./SourceDetailPanel";

describe("SourceDetailPanel", () => {
  const mockClose = vi.fn();

  it("renders nothing when source is null", () => {
    render(
      <SourceDetailPanel source={null} sourceId={null} onClose={mockClose} />,
    );
    // Component returns null, so no detail panel content is rendered
    expect(screen.queryByText(/Source Detail/i)).not.toBeInTheDocument();
  });

  it("renders source ID", () => {
    const source = { ra: 83.82, dec: -5.39, phot_g_mean_mag: 12.5, teff: 5500 };
    render(
      <SourceDetailPanel source={source} sourceId="Gaia-12345" onClose={mockClose} />,
    );
    expect(screen.getByText("Gaia-12345")).toBeInTheDocument();
  });

  it("categorizes coordinates, magnitudes, and other fields", () => {
    const source = {
      ra: 83.82,
      dec: -5.39,
      phot_g_mean_mag: 12.5,
      phot_bp_mean_mag: 13.1,
      teff: 5500,
      parallax: 2.3,
    };
    render(
      <SourceDetailPanel source={source} sourceId="test-id" onClose={mockClose} />,
    );
    // Coordinates section should show ra, dec
    expect(screen.getByText("ra")).toBeInTheDocument();
    expect(screen.getByText("dec")).toBeInTheDocument();
    // Magnitude section should show phot_g_mean_mag
    expect(screen.getByText("phot_g_mean_mag")).toBeInTheDocument();
    // Other fields
    expect(screen.getByText("teff")).toBeInTheDocument();
  });

  it("renders anomaly badge when anomalyInfo is provided", () => {
    const source = { ra: 10, dec: 20 };
    const anomalyInfo = { score: 0.95, severity: "high" as const, anomaly_count: 3 };
    render(
      <SourceDetailPanel
        source={source}
        sourceId="anomaly-source"
        anomalyInfo={anomalyInfo}
        onClose={mockClose}
      />,
    );
    expect(screen.getByText(/3/)).toBeInTheDocument();
    expect(screen.getByText(/0.95/)).toBeInTheDocument();
  });

  it("does not render anomaly badge when count is 0", () => {
    const source = { ra: 10, dec: 20 };
    const anomalyInfo = { score: 0, severity: "low" as const, anomaly_count: 0 };
    render(
      <SourceDetailPanel
        source={source}
        sourceId="normal-source"
        anomalyInfo={anomalyInfo}
        onClose={mockClose}
      />,
    );
    expect(screen.queryByText(/score/)).not.toBeInTheDocument();
  });

  it("truncates other fields to 20 items", () => {
    const source: Record<string, unknown> = {};
    for (let i = 0; i < 25; i++) {
      source[`field_${i}`] = i * 1.1;
    }
    render(
      <SourceDetailPanel source={source} sourceId="many-fields" onClose={mockClose} />,
    );
    expect(screen.getByText(/\+5/)).toBeInTheDocument();
  });
});
