import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import ConfigTab from "./ConfigTab";
import type { LaunchSite, TargetOrbit } from "@/api/types";

vi.mock("../hooks", () => ({
  useDataSources: () => ({
    data: {
      celestrak: { available: true, categories: 10 },
      spacetrack: { available: false },
    },
    isLoading: false,
  }),
}));

const mockSites: LaunchSite[] = [
  { name: "Kourou (CSG)", lat: 5.236, lon: -52.775, country: "French Guiana", operator: "ESA/Arianespace", description: "Europe's Spaceport" },
];

const mockOrbits: TargetOrbit[] = [
  { name: "LEO (400km)", alt_min: 350, alt_max: 450, typical_inc: 51.6, description: "Low Earth Orbit", use_cases: ["ISS"], requires_equatorial: false },
];

function createWrapper() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <I18nextProvider i18n={testI18n}>
        <QueryClientProvider client={qc}>{children}</QueryClientProvider>
      </I18nextProvider>
    );
  };
}

describe("ConfigTab", () => {
  it("renders SiteSelector and OrbitSelector", () => {
    render(
      <ConfigTab sites={mockSites} orbits={mockOrbits} onAssess={vi.fn()} isLoading={false} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByLabelText("Launch Site")).toBeInTheDocument();
    expect(screen.getByLabelText("Target Orbit")).toBeInTheDocument();
  });

  it("renders datetime input", () => {
    render(
      <ConfigTab sites={mockSites} orbits={mockOrbits} onAssess={vi.fn()} isLoading={false} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByLabelText(/Launch Date\/Time/)).toBeInTheDocument();
  });

  it("disables Assess Risk button when no site or orbit selected", () => {
    render(
      <ConfigTab sites={mockSites} orbits={mockOrbits} onAssess={vi.fn()} isLoading={false} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByRole("button", { name: "Assess Risk" })).toBeDisabled();
  });

  it("calls onAssess with request when form is submitted", async () => {
    const handleAssess = vi.fn();
    const user = userEvent.setup();
    render(
      <ConfigTab sites={mockSites} orbits={mockOrbits} onAssess={handleAssess} isLoading={false} />,
      { wrapper: createWrapper() },
    );

    await user.selectOptions(screen.getByLabelText("Launch Site"), "Kourou (CSG)");
    await user.selectOptions(screen.getByLabelText("Target Orbit"), "LEO (400km)");
    await user.click(screen.getByRole("button", { name: "Assess Risk" }));

    expect(handleAssess).toHaveBeenCalledWith({
      launch_site: "Kourou (CSG)",
      target_orbit: "LEO (400km)",
      source: "celestrak",
    });
  });

  it("renders data sources panel with status indicators", () => {
    render(
      <ConfigTab sites={mockSites} orbits={mockOrbits} onAssess={vi.fn()} isLoading={false} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByText("Data Sources")).toBeInTheDocument();
    expect(screen.getByText("Celestrak")).toBeInTheDocument();
    expect(screen.getByText("Space-Track")).toBeInTheDocument();
    expect(screen.getByText(/10 categories/)).toBeInTheDocument();
    expect(screen.getByText(/not configured/)).toBeInTheDocument();
  });
});
