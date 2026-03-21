import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { Toaster } from "sonner";
import { testI18n } from "@/test/test-utils";
import FormulasPage from "./FormulasPage";

vi.mock("react-katex", () => ({
  InlineMath: ({ math }: { math: string }) => <span>{math}</span>,
  BlockMath: ({ math }: { math: string }) => <div>{math}</div>,
}));

vi.mock("@/features/formulas/hooks", () => ({
  useAllFormulas: () => ({ data: [], isLoading: false, error: null }),
  useFormulaVersions: () => ({ data: { versions: [], current_version: 1 }, isLoading: false }),
  useUpdateFormula: () => ({ mutate: vi.fn(), isPending: false }),
  useRevertFormula: () => ({ mutate: vi.fn(), isPending: false }),
  usePreviewFormula: () => ({ mutate: vi.fn(), isPending: false, data: undefined, isError: false }),
  formulaKeys: {
    all: ["formulas"],
    admin: () => ["formulas", "admin"],
    versions: (k: string) => ["formulas", "admin", "versions", k],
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

describe("FormulasPage", () => {
  it("renders title and 3 tabs", () => {
    render(<FormulasPage />, { wrapper: createWrapper() });
    expect(screen.getByText("Formula Management")).toBeInTheDocument();
    expect(screen.getByText("Manage")).toBeInTheDocument();
    expect(screen.getByText("Preview")).toBeInTheDocument();
    expect(screen.getByText("Versions")).toBeInTheDocument();
  });

  it("defaults to Manage tab", () => {
    render(<FormulasPage />, { wrapper: createWrapper() });
    // ManageTab empty state
    expect(screen.getByText(/no formulas/i)).toBeInTheDocument();
  });

  it("switches to Preview tab on click", async () => {
    const user = userEvent.setup();
    render(<FormulasPage />, { wrapper: createWrapper() });
    await user.click(screen.getByText("Preview"));
    // PreviewTab content
    expect(screen.getByText(/select a formula/i)).toBeInTheDocument();
  });

  it("switches to Versions tab on click", async () => {
    const user = userEvent.setup();
    render(<FormulasPage />, { wrapper: createWrapper() });
    await user.click(screen.getByText("Versions"));
    // VersionsTab content
    expect(screen.getByText(/select a formula to view/i)).toBeInTheDocument();
  });
});
