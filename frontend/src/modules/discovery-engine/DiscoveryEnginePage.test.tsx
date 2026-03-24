import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import DiscoveryEnginePage from "./DiscoveryEnginePage";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

// Mock all API hooks used transitively by child components
vi.mock("./hooks", () => ({
  useScan: () => ({ mutate: vi.fn(), isPending: false, isSuccess: false, data: undefined }),
  useRules: () => ({ data: [], isLoading: false }),
  useCreateRule: () => ({ mutate: vi.fn(), isPending: false }),
  useUpdateRule: () => ({ mutate: vi.fn(), isPending: false }),
  useToggleRule: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteRule: () => ({ mutate: vi.fn(), isPending: false }),
  usePOI: () => ({ data: null, isLoading: false, isError: false }),
  usePOIs: () => ({ data: { total: 0, pois: [] }, isLoading: false }),
  useUpdatePOIStatus: () => ({ mutate: vi.fn(), isPending: false }),
  useInterpretPOI: () => ({ mutate: vi.fn(), isPending: false }),
  useDeletePOI: () => ({ mutate: vi.fn(), isPending: false }),
  useStats: () => ({ data: undefined, isLoading: false }),
  useBatchCreatePOIs: () => ({ mutate: vi.fn(), isPending: false }),
}));

vi.mock("react-katex", () => ({
  InlineMath: ({ math }: { math: string }) => <span>{math}</span>,
  BlockMath: ({ math }: { math: string }) => <div>{math}</div>,
}));

vi.mock("@/store/auth", () => ({
  useAuthStore: (selector: (s: { isAdmin: boolean }) => boolean) =>
    selector({ isAdmin: false }),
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
          <MemoryRouter>{children}</MemoryRouter>
        </QueryClientProvider>
      </I18nextProvider>
    );
  };
}

describe("DiscoveryEnginePage", () => {
  it("renders title and 5 tabs", () => {
    render(<DiscoveryEnginePage />, { wrapper: createWrapper() });
    expect(screen.getByText("Discovery Engine")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Scan" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "POIs" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Rules" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Stats" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Options" })).toBeInTheDocument();
  });

  it("defaults to Scan tab active", () => {
    render(<DiscoveryEnginePage />, { wrapper: createWrapper() });
    expect(screen.getByRole("tab", { name: "Scan" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("Target")).toBeInTheDocument();
  });

  it("switches to Rules tab on click", async () => {
    const user = userEvent.setup();
    render(<DiscoveryEnginePage />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("tab", { name: "Rules" }));
    expect(screen.getByRole("tab", { name: "Rules" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("Discovery Rules")).toBeInTheDocument();
  });

  it("switches to Stats tab and shows empty state", async () => {
    const user = userEvent.setup();
    render(<DiscoveryEnginePage />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("tab", { name: "Stats" }));
    expect(screen.getByText(/no statistics/i)).toBeInTheDocument();
  });

  it("switches to Options tab", async () => {
    const user = userEvent.setup();
    render(<DiscoveryEnginePage />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("tab", { name: "Options" }));
    expect(screen.getByRole("tab", { name: "Options" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText(/no formulas/i)).toBeInTheDocument();
  });
});
