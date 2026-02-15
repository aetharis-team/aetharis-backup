import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import ConfigTab from "./ConfigTab";
import type { LaunchSite, TargetOrbit } from "../types";

const mockSites: LaunchSite[] = [
  { name: "Kourou (CSG)", lat: 5.236, lon: -52.775, country: "French Guiana", operator: "ESA/Arianespace", description: "Europe's Spaceport" },
];

const mockOrbits: TargetOrbit[] = [
  { name: "LEO (400km)", alt_min: 350, alt_max: 450, typical_inc: 51.6, description: "Low Earth Orbit", use_cases: ["ISS"] },
];

describe("ConfigTab", () => {
  it("renders SiteSelector and OrbitSelector", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ConfigTab sites={mockSites} orbits={mockOrbits} onAssess={vi.fn()} isLoading={false} />
      </I18nextProvider>
    );
    expect(screen.getByLabelText("Launch Site")).toBeInTheDocument();
    expect(screen.getByLabelText("Target Orbit")).toBeInTheDocument();
  });

  it("renders datetime input", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ConfigTab sites={mockSites} orbits={mockOrbits} onAssess={vi.fn()} isLoading={false} />
      </I18nextProvider>
    );
    expect(screen.getByLabelText(/Launch Date\/Time/)).toBeInTheDocument();
  });

  it("disables Assess Risk button when no site or orbit selected", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ConfigTab sites={mockSites} orbits={mockOrbits} onAssess={vi.fn()} isLoading={false} />
      </I18nextProvider>
    );
    expect(screen.getByRole("button", { name: "Assess Risk" })).toBeDisabled();
  });

  it("calls onAssess with request when form is submitted", async () => {
    const handleAssess = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <ConfigTab sites={mockSites} orbits={mockOrbits} onAssess={handleAssess} isLoading={false} />
      </I18nextProvider>
    );

    await user.selectOptions(screen.getByLabelText("Launch Site"), "Kourou (CSG)");
    await user.selectOptions(screen.getByLabelText("Target Orbit"), "LEO (400km)");
    await user.click(screen.getByRole("button", { name: "Assess Risk" }));

    expect(handleAssess).toHaveBeenCalledWith({
      launch_site: "Kourou (CSG)",
      target_orbit: "LEO (400km)",
    });
  });
});
