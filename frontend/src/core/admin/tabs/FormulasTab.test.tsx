import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import FormulasTab from "./FormulasTab";

vi.mock("react-katex", () => ({
  InlineMath: ({ math }: { math: string }) => <span>{math}</span>,
  BlockMath: ({ math }: { math: string }) => <div>{math}</div>,
}));

const mockUseAllFormulas = vi.fn();

vi.mock("@/api/hooks/useAdminFormulas", () => ({
  useAllFormulas: (...args: unknown[]) => mockUseAllFormulas(...args),
  useFormulaVersions: () => ({ data: { versions: [], current_version: 1 }, isLoading: false }),
  useUpdateFormula: () => ({ mutate: vi.fn(), isPending: false }),
  useRevertFormula: () => ({ mutate: vi.fn(), isPending: false }),
}));

function wrapper({ children }: { children: React.ReactNode }) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return (
    <I18nextProvider i18n={testI18n}>
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    </I18nextProvider>
  );
}

describe("FormulasTab", () => {
  it("renders loading state", () => {
    mockUseAllFormulas.mockReturnValue({ data: undefined, isLoading: true, error: null });
    render(<FormulasTab />, { wrapper });
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });

  it("renders error state", () => {
    mockUseAllFormulas.mockReturnValue({ data: undefined, isLoading: false, error: new Error("fail") });
    render(<FormulasTab />, { wrapper });
    expect(screen.getByText(/error/i)).toBeInTheDocument();
  });

  it("renders formulas grouped by module", () => {
    mockUseAllFormulas.mockReturnValue({
      data: {
        formulas: [
          {
            id: "1", key: "cosmic_queries.formula1", name: "Formula 1",
            description: "Desc 1", expression: "x+1", parameters: {},
            latex: "x+1", category: "transform", module: "cosmic_queries",
            is_system: true, version: 1, created_at: "2026-01-01", updated_at: null,
            validity_range_min: null, validity_range_max: null, source: "Test",
          },
          {
            id: "2", key: "launch_risk.formula2", name: "Formula 2",
            description: "Desc 2", expression: "y*2", parameters: {},
            latex: "y*2", category: "risk", module: "launch_risk",
            is_system: true, version: 1, created_at: "2026-01-01", updated_at: null,
            validity_range_min: null, validity_range_max: null, source: "Test",
          },
        ],
        total: 2, offset: 0, limit: 200,
      },
      isLoading: false,
      error: null,
    });
    render(<FormulasTab />, { wrapper });
    expect(screen.getByText("2 formulas across 2 modules")).toBeInTheDocument();
    expect(screen.getByText("cosmic queries")).toBeInTheDocument();
    expect(screen.getByText("launch risk")).toBeInTheDocument();
    expect(screen.getByText("Formula 1")).toBeInTheDocument();
    expect(screen.getByText("Formula 2")).toBeInTheDocument();
  });

  it("shows expand button on each formula card", () => {
    mockUseAllFormulas.mockReturnValue({
      data: {
        formulas: [
          {
            id: "1", key: "test.f1", name: "Test",
            description: "Test", expression: "x", parameters: {},
            latex: "x", category: "cat", module: "test",
            is_system: true, version: 1, created_at: "2026-01-01", updated_at: null,
            validity_range_min: null, validity_range_max: null, source: "",
          },
        ],
        total: 1, offset: 0, limit: 200,
      },
      isLoading: false,
      error: null,
    });
    render(<FormulasTab />, { wrapper });
    expect(screen.getByText("Expand")).toBeInTheDocument();
  });
});
