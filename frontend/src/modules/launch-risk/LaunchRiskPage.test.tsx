import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import LaunchRiskPage from "./LaunchRiskPage";

vi.mock("./api", () => ({
  useSites: () => ({
    data: { sites: [{ name: "Kourou (CSG)", lat: 5.236, lon: -52.775, country: "French Guiana", operator: "ESA", description: "Spaceport" }], count: 1 },
    isLoading: false,
  }),
  useOrbits: () => ({
    data: { orbits: [{ name: "LEO (400km)", alt_min: 350, alt_max: 450, typical_inc: 51.6, description: "Low Earth Orbit", use_cases: ["ISS"] }], count: 1 },
    isLoading: false,
  }),
  useAssessRisk: () => ({ mutate: vi.fn(), isPending: false }),
}));

function createWrapper() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <I18nextProvider i18n={testI18n}>
        <QueryClientProvider client={qc}>
          <MemoryRouter>{children}</MemoryRouter>
        </QueryClientProvider>
      </I18nextProvider>
    );
  };
}

describe("LaunchRiskPage", () => {
  it("renders title and 3 tabs", () => {
    render(<LaunchRiskPage />, { wrapper: createWrapper() });
    expect(screen.getByText("Launch Risk")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Config" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Results" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Windows" })).toBeInTheDocument();
  });

  it("defaults to Config tab active", () => {
    render(<LaunchRiskPage />, { wrapper: createWrapper() });
    expect(screen.getByRole("tab", { name: "Config" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("Launch Site")).toBeInTheDocument();
  });

  it("switches to Results tab on click", async () => {
    const user = userEvent.setup();
    render(<LaunchRiskPage />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("tab", { name: "Results" }));
    expect(screen.getByRole("tab", { name: "Results" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText(/No assessment results yet/)).toBeInTheDocument();
  });

  it("switches to Windows tab on click", async () => {
    const user = userEvent.setup();
    render(<LaunchRiskPage />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("tab", { name: "Windows" }));
    expect(screen.getByRole("tab", { name: "Windows" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText(/No launch windows available/)).toBeInTheDocument();
  });
});
