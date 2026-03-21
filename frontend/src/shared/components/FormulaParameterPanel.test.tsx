import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import FormulaParameterPanel from "@/features/formulas/components/FormulaParameterPanel";

vi.mock("react-katex", () => ({
  InlineMath: ({ math }: { math: string }) => <span>{math}</span>,
  BlockMath: ({ math }: { math: string }) => <div>{math}</div>,
}));

const mockFormulas = [
  {
    id: "f1",
    key: "test.formula_1",
    name: "Test Formula 1",
    description: "A test formula",
    expression: "c0 + c1*x",
    parameters: {
      c0: { default: 0.5, min: 0, max: 1, step: 0.01, unit: "mag", color: "#2196F3" },
      c1: { default: 1.0, min: 0, max: 5, step: 0.1, unit: "mag", color: "#4CAF50" },
    },
    latex: "c_0 + c_1 x",
    category: "transform",
    module: "test",
    is_system: true,
    version: 1,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: null,
    validity_range_min: null,
    validity_range_max: null,
    source: "Test",
  },
];

const mockUseModuleFormulas = vi.fn();
const mockUseUserOverrides = vi.fn();
const mockUpdateMutate = vi.fn();
const mockDeleteMutate = vi.fn();

vi.mock("@/features/formulas/hooks", () => ({
  useModuleFormulas: (...args: unknown[]) => mockUseModuleFormulas(...args),
  useUserOverrides: (...args: unknown[]) => mockUseUserOverrides(...args),
  useUpdateOverride: () => ({ mutate: mockUpdateMutate, isPending: false }),
  useDeleteOverride: () => ({ mutate: mockDeleteMutate }),
  formulaKeys: { all: ["formulas"], module: (m: string) => ["formulas", "module", m], overrides: () => ["formulas", "overrides"] },
}));

function wrapper({ children }: { children: React.ReactNode }) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
}

describe("FormulaParameterPanel", () => {
  beforeEach(() => {
    mockUseModuleFormulas.mockReturnValue({
      data: mockFormulas,
      isLoading: false,
      error: null,
    });
    mockUseUserOverrides.mockReturnValue({
      data: [],
      isLoading: false,
    });
  });

  it("renders formula name and description", () => {
    render(<FormulaParameterPanel module="test" />, { wrapper });
    expect(screen.getByText("Test Formula 1")).toBeInTheDocument();
    expect(screen.getByText("A test formula")).toBeInTheDocument();
  });

  it("renders parameter sliders", () => {
    render(<FormulaParameterPanel module="test" />, { wrapper });
    expect(screen.getByText("c0")).toBeInTheDocument();
    expect(screen.getByText("c1")).toBeInTheDocument();
  });

  it("renders LaTeX formula", () => {
    render(<FormulaParameterPanel module="test" />, { wrapper });
    expect(screen.getByText("c_0 + c_1 x")).toBeInTheDocument();
  });

  it("renders loading state", () => {
    mockUseModuleFormulas.mockReturnValue({
      data: undefined,
      isLoading: true,
      error: null,
    });
    render(<FormulaParameterPanel module="test" />, { wrapper });
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });

  it("renders error state", () => {
    mockUseModuleFormulas.mockReturnValue({
      data: undefined,
      isLoading: false,
      error: new Error("Network error"),
    });
    render(<FormulaParameterPanel module="test" />, { wrapper });
    expect(screen.getByText(/error/i)).toBeInTheDocument();
  });
});
