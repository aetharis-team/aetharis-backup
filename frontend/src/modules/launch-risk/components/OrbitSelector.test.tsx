import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import OrbitSelector from "./OrbitSelector";
import type { TargetOrbit } from "@/api/types";

const mockOrbits: TargetOrbit[] = [
  { name: "LEO (400km)", alt_min: 350, alt_max: 450, typical_inc: 51.6, description: "Low Earth Orbit - ISS altitude", use_cases: ["ISS resupply", "Crewed missions"], requires_equatorial: false },
  { name: "SSO (600km)", alt_min: 550, alt_max: 650, typical_inc: 97.8, description: "Sun-Synchronous Orbit", use_cases: ["Earth observation"], requires_equatorial: false },
];

describe("OrbitSelector", () => {
  it("renders select with orbits", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitSelector orbits={mockOrbits} value="" onChange={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByLabelText("Target Orbit")).toBeInTheDocument();
    expect(screen.getByText("LEO (400km)")).toBeInTheDocument();
    expect(screen.getByText("SSO (600km)")).toBeInTheDocument();
  });

  it("shows details of selected orbit", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitSelector orbits={mockOrbits} value="LEO (400km)" onChange={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText("350-450 km")).toBeInTheDocument();
    expect(screen.getByText(/51\.6/)).toBeInTheDocument();
    expect(screen.getByText("ISS resupply")).toBeInTheDocument();
    expect(screen.getByText("Crewed missions")).toBeInTheDocument();
    expect(screen.getByText(/Low Earth Orbit/)).toBeInTheDocument();
  });

  it("calls onChange when selection changes", async () => {
    const handleChange = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitSelector orbits={mockOrbits} value="" onChange={handleChange} />
      </I18nextProvider>
    );
    await user.selectOptions(screen.getByLabelText("Target Orbit"), "SSO (600km)");
    expect(handleChange).toHaveBeenCalledWith("SSO (600km)");
  });

  it("toggles to custom mode and shows altitude/inclination inputs", async () => {
    const handleChange = vi.fn();
    const handleCustomChange = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitSelector
          orbits={mockOrbits}
          value=""
          onChange={handleChange}
          customAltitude={400}
          customInclination={51.6}
          onCustomChange={handleCustomChange}
        />
      </I18nextProvider>
    );

    await user.click(screen.getByText("Custom orbit"));
    expect(handleChange).toHaveBeenCalledWith("custom");
    expect(screen.getByLabelText(/Altitude/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Inclination/)).toBeInTheDocument();
  });

  it("toggles back to preset mode", async () => {
    const handleChange = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <OrbitSelector
          orbits={mockOrbits}
          value="custom"
          onChange={handleChange}
          customAltitude={400}
          customInclination={51.6}
          onCustomChange={vi.fn()}
        />
      </I18nextProvider>
    );

    await user.click(screen.getByText("Preset orbits"));
    expect(handleChange).toHaveBeenCalledWith("");
  });
});
