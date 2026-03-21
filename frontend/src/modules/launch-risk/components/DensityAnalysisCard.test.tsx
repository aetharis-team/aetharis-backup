import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import DensityAnalysisCard from "./DensityAnalysisCard";
import type { DensityAnalysisSchema } from "@/api/types";

const mockDensity: DensityAnalysisSchema = {
  total_objects: 500,
  debris_count: 200,
  satellite_count: 250,
  rocket_body_count: 50,
  altitude_band: "350-450 km",
  shell_volume_km3: 1e9,
  density_per_1000km3: 0.5,
  risk_level: "moderate",
  data_available: true,
};

describe("DensityAnalysisCard", () => {
  it("renders object counts", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <DensityAnalysisCard density={mockDensity} />
      </I18nextProvider>
    );
    expect(screen.getByText("500")).toBeInTheDocument();
    expect(screen.getByText("200")).toBeInTheDocument();
    expect(screen.getByText("250")).toBeInTheDocument();
    expect(screen.getByText("50")).toBeInTheDocument();
  });

  it("renders altitude band and density", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <DensityAnalysisCard density={mockDensity} />
      </I18nextProvider>
    );
    expect(screen.getByText(/350-450 km/)).toBeInTheDocument();
    expect(screen.getByText(/0\.5000/)).toBeInTheDocument();
  });

  it("shows unavailable state when data_available is false (LR-3 regression)", () => {
    const unavailableDensity: DensityAnalysisSchema = {
      total_objects: 0,
      debris_count: 0,
      satellite_count: 0,
      rocket_body_count: 0,
      density_per_1000km3: 0,
      risk_level: "unknown",
      data_available: false,
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <DensityAnalysisCard density={unavailableDensity} />
      </I18nextProvider>
    );
    expect(screen.getByText("N/A")).toBeInTheDocument();
    expect(screen.queryByText("0")).not.toBeInTheDocument();
  });

  it("renders risk level badge", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <DensityAnalysisCard density={mockDensity} />
      </I18nextProvider>
    );
    expect(screen.getByText("moderate")).toBeInTheDocument();
  });

  it("regression_ISSUE37A: hides badge when risk_level is unknown", () => {
    const unknownDensity: DensityAnalysisSchema = {
      ...mockDensity,
      risk_level: "unknown",
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <DensityAnalysisCard density={unknownDensity} />
      </I18nextProvider>
    );
    expect(screen.queryByText("unknown")).not.toBeInTheDocument();
  });
});
