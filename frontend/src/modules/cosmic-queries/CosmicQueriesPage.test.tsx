import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import CosmicQueriesPage from "./CosmicQueriesPage";

// Mock all API hooks used transitively by child components
vi.mock("./api", () => ({
  useCatalogs: () => ({ data: { catalogs: {} }, isLoading: false }),
  useQueryCatalog: () => ({ data: undefined, isLoading: false, isFetching: false, isError: false }),
  useCrossmatch: () => ({ data: undefined, isLoading: false, isFetching: false, isError: false }),
  useResolveObject: () => ({ data: undefined, isLoading: false, isError: false }),
  useDetectAnomalies: () => ({ mutate: vi.fn(), isPending: false }),
  useInterpretAnomaly: () => ({ mutate: vi.fn(), isPending: false }),
  useLLMStatus: () => ({ data: { available: false }, isLoading: false }),
  useHistory: () => ({ data: [], isLoading: false }),
  useSavedQueries: () => ({ data: [], isLoading: false }),
  useToggleFavorite: () => ({ mutate: vi.fn() }),
  useSaveQuery: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteSavedQuery: () => ({ mutate: vi.fn(), isPending: false }),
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

describe("CosmicQueriesPage", () => {
  it("renders title and 4 tabs", () => {
    render(<CosmicQueriesPage />, { wrapper: createWrapper() });
    expect(screen.getByText("Cosmic Queries")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Search" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Results" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Anomalies" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "History" })).toBeInTheDocument();
  });

  it("defaults to Search tab active", () => {
    render(<CosmicQueriesPage />, { wrapper: createWrapper() });
    expect(screen.getByRole("tab", { name: "Search" })).toHaveAttribute("aria-selected", "true");
    // SearchTab content present
    expect(screen.getByLabelText(/RA/)).toBeInTheDocument();
  });

  it("switches to Results tab on click", async () => {
    const user = userEvent.setup();
    render(<CosmicQueriesPage />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("tab", { name: "Results" }));
    expect(screen.getByRole("tab", { name: "Results" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText(/run a search/i)).toBeInTheDocument();
  });

  it("switches to History tab and shows empty state", async () => {
    const user = userEvent.setup();
    render(<CosmicQueriesPage />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("tab", { name: "History" }));
    expect(screen.getByText("No query history yet.")).toBeInTheDocument();
  });
});
