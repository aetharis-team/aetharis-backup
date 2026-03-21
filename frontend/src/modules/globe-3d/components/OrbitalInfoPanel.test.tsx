import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import OrbitalInfoPanel from "./OrbitalInfoPanel";
import type { OrbitalInfoResponse } from "@/api/types";
import type { GroundTrackSettings } from "../types";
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

  it("does not render ground track controls when no settings provided", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitalInfoPanel data={mockData} />
      </I18nextProvider>,
    );
    expect(screen.queryByLabelText("Duration")).not.toBeInTheDocument();
  });

  it("renders ground track controls when settings provided", () => {
    const settings: GroundTrackSettings = {
      showGroundTrack: false,
      show3DTrack: false,
      durationMinutes: 90,
      stepSeconds: 60,
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitalInfoPanel
          data={mockData}
          groundTrackSettings={settings}
          onGroundTrackSettingsChange={() => {}}
        />
      </I18nextProvider>,
    );
    expect(screen.getByLabelText(/Duration/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Resolution/)).toBeInTheDocument();
  });

  it("calls onGroundTrackSettingsChange when checkbox toggled", async () => {
    const user = userEvent.setup();
    const settings: GroundTrackSettings = {
      showGroundTrack: false,
      show3DTrack: false,
      durationMinutes: 90,
      stepSeconds: 60,
    };
    const onChange = vi.fn();
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitalInfoPanel
          data={mockData}
          groundTrackSettings={settings}
          onGroundTrackSettingsChange={onChange}
        />
      </I18nextProvider>,
    );
    const checkboxes = screen.getAllByRole("checkbox");
    // First checkbox is Ground Track, second is 3D Track
    expect(checkboxes[0]).toBeDefined();
    await user.click(checkboxes[0]!);
    expect(onChange).toHaveBeenCalledWith({
      ...settings,
      showGroundTrack: true,
    });
  });

  it("shows loading indicator when groundTrackLoading is true", () => {
    const settings: GroundTrackSettings = {
      showGroundTrack: true,
      show3DTrack: false,
      durationMinutes: 90,
      stepSeconds: 60,
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitalInfoPanel
          data={mockData}
          groundTrackSettings={settings}
          onGroundTrackSettingsChange={() => {}}
          groundTrackLoading
        />
      </I18nextProvider>,
    );
    expect(screen.getByText("Computing track...")).toBeInTheDocument();
  });
});
