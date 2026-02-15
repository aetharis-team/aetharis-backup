import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import OrbitalInfoPanel from "./OrbitalInfoPanel";
import type { OrbitalInfoResponse } from "../types";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

const mockData: OrbitalInfoResponse = {
  norad_id: 25544,
  inclination_deg: 51.64,
  eccentricity: 0.000123,
  period_minutes: 92.87,
  altitude_km_approx: 408.3,
  orbit_type: "LEO",
  raan_deg: 120.56,
  arg_perigee_deg: 45.23,
  mean_motion_rev_day: 15.4921,
  error: null,
};

describe("OrbitalInfoPanel", () => {
  it("renders orbital data", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitalInfoPanel data={mockData} />
      </I18nextProvider>,
    );
    expect(screen.getByText("Orbital Parameters -- NORAD 25544")).toBeInTheDocument();
    expect(screen.getByText("LEO")).toBeInTheDocument();
    expect(screen.getByText("51.64 deg")).toBeInTheDocument();
    expect(screen.getByText("92.87 min")).toBeInTheDocument();
    expect(screen.getByText("408.3 km")).toBeInTheDocument();
  });

  it("renders empty state when no data", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitalInfoPanel />
      </I18nextProvider>,
    );
    expect(screen.getByText("Select a satellite to view orbital information")).toBeInTheDocument();
  });

  it("renders error message when error field present", () => {
    const errorData: OrbitalInfoResponse = {
      ...mockData,
      error: "TLE data not found",
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitalInfoPanel data={errorData} />
      </I18nextProvider>,
    );
    expect(screen.getByText("TLE data not found")).toBeInTheDocument();
  });
});
