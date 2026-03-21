import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import HistoryTab from "./HistoryTab";

const mockUseHistory = vi.fn();
const mockUseSavedQueries = vi.fn();

vi.mock("../hooks", () => ({
  useHistory: () => mockUseHistory(),
  useSavedQueries: () => mockUseSavedQueries(),
  useToggleFavorite: () => ({ mutate: vi.fn() }),
  useSaveQuery: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteSavedQuery: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteHistoryEntry: () => ({ mutate: vi.fn(), isPending: false }),
  useRenameHistoryEntry: () => ({ mutate: vi.fn(), isPending: false }),
}));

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

describe("HistoryTab", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseHistory.mockReturnValue({ data: [], isLoading: false });
    mockUseSavedQueries.mockReturnValue({ data: [], isLoading: false });
  });

  it("shows empty states for both sections", () => {
    render(<HistoryTab onLoadQuery={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByText("No query history yet.")).toBeInTheDocument();
    expect(screen.getByText("No saved queries yet.")).toBeInTheDocument();
  });

  it("renders history entries when available", () => {
    mockUseHistory.mockReturnValue({
      data: [
        {
          id: "h-1",
          display_label: "Gaia cone search RA=83.6",
          result_count: 42,
          query_params: { ra: 83.6 },
          is_favorite: false,
          created_at: "2026-02-14T12:00:00Z",
        },
      ],
      isLoading: false,
    });
    render(<HistoryTab onLoadQuery={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByText(/Gaia cone search/)).toBeInTheDocument();
    expect(screen.getByText(/42 results/)).toBeInTheDocument();
  });

  it("renders saved queries when available", () => {
    mockUseSavedQueries.mockReturnValue({
      data: [
        {
          id: "s-1",
          name: "My search",
          description: "Around Orion",
          query_params: {},
          created_at: "2026-02-14T10:00:00Z",
        },
      ],
      isLoading: false,
    });
    render(<HistoryTab onLoadQuery={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByText("My search")).toBeInTheDocument();
    expect(screen.getByText("Around Orion")).toBeInTheDocument();
  });
});
