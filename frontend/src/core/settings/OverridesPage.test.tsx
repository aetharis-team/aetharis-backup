import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { Toaster } from "sonner";
import { testI18n } from "@/test/test-utils";
import OverridesPage from "./OverridesPage";

vi.mock("react-katex", () => ({
  InlineMath: ({ math }: { math: string }) => <span>{math}</span>,
  BlockMath: ({ math }: { math: string }) => <div>{math}</div>,
}));

const mockUseUserOverrides = vi.fn();
const mockUseModuleFormulas = vi.fn();

vi.mock("@/features/formulas/hooks", () => ({
  useUserOverrides: (...args: unknown[]) => mockUseUserOverrides(...args),
  useModuleFormulas: (...args: unknown[]) => mockUseModuleFormulas(...args),
  useUpdateOverride: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteOverride: () => ({ mutate: vi.fn(), isPending: false }),
  formulaKeys: {
    all: ["formulas"],
    module: (m: string) => ["formulas", "module", m],
    overrides: () => ["formulas", "overrides"],
  },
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

describe("OverridesPage", () => {
  it("renders loading state", () => {
    mockUseUserOverrides.mockReturnValue({ data: undefined, isLoading: true, error: null });
    mockUseModuleFormulas.mockReturnValue({ data: [], isLoading: false });
    render(<OverridesPage />, { wrapper: createWrapper() });
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("renders error state", () => {
    mockUseUserOverrides.mockReturnValue({ data: undefined, isLoading: false, error: new Error("fail") });
    mockUseModuleFormulas.mockReturnValue({ data: [], isLoading: false });
    render(<OverridesPage />, { wrapper: createWrapper() });
    expect(screen.getByText(/failed to load/i)).toBeInTheDocument();
  });

  it("renders empty state when no overrides", () => {
    mockUseUserOverrides.mockReturnValue({ data: [], isLoading: false, error: null });
    mockUseModuleFormulas.mockReturnValue({ data: [], isLoading: false });
    render(<OverridesPage />, { wrapper: createWrapper() });
    expect(screen.getByText("My Formula Overrides")).toBeInTheDocument();
    expect(screen.getByText(/no overrides yet/i)).toBeInTheDocument();
  });

  it("renders overrides grouped by module", () => {
    mockUseUserOverrides.mockReturnValue({
      data: [
        {
          id: "o1", user_id: "u1", formula_key: "launch_risk.drag",
          parameters: { cd: 2.2 }, created_at: "2026-01-01", updated_at: "2026-01-01",
        },
      ],
      isLoading: false,
      error: null,
    });
    mockUseModuleFormulas.mockReturnValue({
      data: [
        {
          id: "f1", key: "launch_risk.drag", name: "Drag Formula",
          expression: "cd * A", parameters: { cd: { default: 2.0, min: 0, max: 5, step: 0.1, unit: "" } },
          latex: "C_d \\cdot A", category: "aero", module: "launch_risk",
          is_system: true, version: 1, created_at: "2026-01-01", updated_at: null,
          validity_range_min: null, validity_range_max: null, source: "",
        },
      ],
      isLoading: false,
    });
    render(<OverridesPage />, { wrapper: createWrapper() });
    expect(screen.getByText("launch risk")).toBeInTheDocument();
    expect(screen.getByText("Drag Formula")).toBeInTheDocument();
  });
});
