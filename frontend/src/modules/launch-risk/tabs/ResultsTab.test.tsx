import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import ResultsTab from "./ResultsTab";
import type { RiskAssessmentResponse } from "@/api/types";

const mockResult: RiskAssessmentResponse = {
  overall_score: 42.5,
  risk_level: "Medium",
  success_probability: 85.0,
  collision_probability: 0.0003,
  conjunction_events: 2,
  risk_factors: {
    debris_density: 12.5,
    collision_probability: 18.0,
    conjunction_events: 8.0,
    orbital_congestion: 6.5,
    temporal: 4.0,
    total: 49.0,
  },
  high_risk_objects: [
    { norad_id: 25544, name: "ISS (ZARYA)", distance_km: 12.3, risk_level: "moderate", object_type: "PAYLOAD" },
  ],
  recommendations: [
    {
      key: "altitudeAdjustment",
      text: "Consider altitude adjustment to reduce debris exposure",
      urgency: "warning",
      type: "avoidance",
      delta_v_ms: 1.9,
      timing: "T-2h",
    },
    {
      key: "nominal",
      text: "Launch conditions nominal - proceed with standard protocols",
      urgency: "nominal",
      type: "general",
    },
  ],
  optimal_windows: [],
  density_analysis: {
    total_objects: 500,
    debris_count: 200,
    satellite_count: 250,
    rocket_body_count: 50,
    altitude_band: "350-450 km",
    shell_volume_km3: 1e9,
    density_per_1000km3: 0.5,
    risk_level: "moderate",
    data_available: true,
  },
};

describe("ResultsTab", () => {
  it("renders empty state when no results", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab result={null} />
      </I18nextProvider>
    );
    expect(screen.getByText(/No assessment results yet/)).toBeInTheDocument();
  });

  it("renders RiskScoreDisplay with score and level", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab result={mockResult} />
      </I18nextProvider>
    );
    expect(screen.getByText("42.5")).toBeInTheDocument();
    expect(screen.getByText("Medium")).toBeInTheDocument();
  });

  it("renders RiskFactorsCard", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab result={mockResult} />
      </I18nextProvider>
    );
    expect(screen.getByText("Risk Factors")).toBeInTheDocument();
    expect(screen.getByText("49.0 / 100")).toBeInTheDocument();
  });

  it("renders HighRiskObjectsTable", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab result={mockResult} />
      </I18nextProvider>
    );
    expect(screen.getByText("ISS (ZARYA)")).toBeInTheDocument();
  });

  it("renders DensityAnalysisCard", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab result={mockResult} />
      </I18nextProvider>
    );
    expect(screen.getByText("Orbital Density Analysis")).toBeInTheDocument();
    expect(screen.getByText("500")).toBeInTheDocument();
  });

  it("renders structured recommendations with urgency badges", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab result={mockResult} />
      </I18nextProvider>
    );
    expect(screen.getByText("Recommendations")).toBeInTheDocument();
    expect(screen.getByText("Warning")).toBeInTheDocument();
    expect(screen.getByText("Nominal")).toBeInTheDocument();
    expect(screen.getByText("Avoidance")).toBeInTheDocument();
    expect(screen.getByText("General")).toBeInTheDocument();
  });

  it("renders delta-v and timing metadata", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTab result={mockResult} />
      </I18nextProvider>
    );
    expect(screen.getByText("1.9 m/s")).toBeInTheDocument();
    expect(screen.getByText("T-2h")).toBeInTheDocument();
  });
});
