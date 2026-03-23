import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { toast, Toaster } from "sonner";
import { testI18n } from "@/test/test-utils";
import LaunchRiskPage from "./LaunchRiskPage";

const mockAssessMutate = vi.fn();
const mockUseSites = vi.fn();
const mockUseOrbits = vi.fn();

vi.mock("./hooks", () => ({
  useSites: () => mockUseSites(),
  useOrbits: () => mockUseOrbits(),
  useAssessRisk: () => ({ mutate: mockAssessMutate, isPending: false }),
  useDataSources: () => ({
    data: { celestrak: { available: true, categories: 10 }, spacetrack: { available: false } },
    isLoading: false,
  }),
  useAssessmentDetail: () => ({ data: null, isLoading: false }),
  useAssessmentHistory: () => ({ data: { items: [], total: 0 }, isLoading: false }),
  useDeleteAssessment: () => ({ mutate: vi.fn() }),
}));

vi.mock("react-katex", () => ({
  InlineMath: ({ math }: { math: string }) => <span>{math}</span>,
  BlockMath: ({ math }: { math: string }) => <div>{math}</div>,
}));

vi.mock("@/features/formulas/hooks", () => ({
  useModuleFormulas: () => ({ data: [], isLoading: false, error: null }),
  useUserOverrides: () => ({ data: [], isLoading: false }),
  useUpdateOverride: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteOverride: () => ({ mutate: vi.fn() }),
  formulaKeys: { all: ["formulas"], module: (m: string) => ["formulas", "module", m], overrides: () => ["formulas", "overrides"] },
}));

function createWrapper() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <I18nextProvider i18n={testI18n}>
        <QueryClientProvider client={qc}>
          <Toaster />
          <MemoryRouter>{children}</MemoryRouter>
        </QueryClientProvider>
      </I18nextProvider>
    );
  };
}

describe("LaunchRiskPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseSites.mockReturnValue({
      data: {
        sites: [{ name: "Kourou (CSG)", lat: 5.236, lon: -52.775, country: "French Guiana", operator: "ESA", description: "Spaceport" }],
        count: 1,
      },
      isLoading: false,
    });
    mockUseOrbits.mockReturnValue({
      data: {
        orbits: [{ name: "LEO (400km)", alt_min: 350, alt_max: 450, typical_inc: 51.6, description: "Low Earth Orbit", use_cases: ["ISS"] }],
        count: 1,
      },
      isLoading: false,
    });
  });

  it("renders title and 5 tabs", () => {
    render(<LaunchRiskPage />, { wrapper: createWrapper() });
    expect(screen.getByText("Launch Risk")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Config" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Results" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Windows" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "History" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Options" })).toBeInTheDocument();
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

  it("switches to Options tab", async () => {
    const user = userEvent.setup();
    render(<LaunchRiskPage />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("tab", { name: "Options" }));
    expect(screen.getByRole("tab", { name: "Options" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText(/no formulas/i)).toBeInTheDocument();
  });

  it("shows toast on assess failure", async () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockAssessMutate.mockImplementation((_req: unknown, opts?: { onError?: (e: Error) => void }) => {
      opts?.onError?.(new Error("Server Error"));
    });
    const user = userEvent.setup();
    render(<LaunchRiskPage />, { wrapper: createWrapper() });
    // Select site and orbit to enable the assess button
    await user.selectOptions(screen.getByLabelText("Launch Site"), "Kourou (CSG)");
    await user.selectOptions(screen.getByLabelText("Target Orbit"), "LEO (400km)");
    await user.click(screen.getByRole("button", { name: /assess risk/i }));
    expect(toastSpy).toHaveBeenCalledWith("Risk assessment failed");
    toastSpy.mockRestore();
    mockAssessMutate.mockReset();
  });

  it("shows error alert and toast when sites query fails", () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockUseSites.mockReturnValue({ data: undefined, isLoading: false, isError: true });
    render(<LaunchRiskPage />, { wrapper: createWrapper() });
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Failed to load launch configuration");
    expect(toastSpy).toHaveBeenCalledWith("Failed to load launch configuration");
    toastSpy.mockRestore();
  });

  it("shows error alert and toast when orbits query fails", () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockUseOrbits.mockReturnValue({ data: undefined, isLoading: false, isError: true });
    render(<LaunchRiskPage />, { wrapper: createWrapper() });
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Failed to load launch configuration");
    expect(toastSpy).toHaveBeenCalledWith("Failed to load launch configuration");
    toastSpy.mockRestore();
  });
});
