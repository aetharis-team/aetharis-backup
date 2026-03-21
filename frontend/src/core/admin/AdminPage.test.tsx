import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import AdminPage from "./AdminPage";

// Mock all API hooks used by tabs
vi.mock("./api", () => ({
  adminKeys: { all: ["admin"] as const },
  useUsers: () => ({ data: { users: [], total: 0 }, isLoading: false }),
  useUpdateUserRole: () => ({ mutate: vi.fn(), isPending: false }),
  useUserUsage: () => ({ data: null, isLoading: false }),
  usePipelineStatus: () => ({ data: [], isLoading: false }),
  usePipelineHistory: () => ({ data: { runs: [], total: 0 }, isLoading: false }),
  useTriggerPipeline: () => ({ mutate: vi.fn(), isPending: false }),
  useSourceHealth: () => ({ data: [], isLoading: false }),
  useCacheStats: () => ({ data: null, isLoading: false }),
  useClearCache: () => ({ mutate: vi.fn(), isPending: false }),
  useGdprPendingDeletions: () => ({ data: { users: [] }, isLoading: false }),
  usePurgeUser: () => ({ mutate: vi.fn(), isPending: false }),
}));

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <I18nextProvider i18n={testI18n}>
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <AdminPage />
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

describe("AdminPage", () => {
  it("renders title", () => {
    renderPage();
    expect(screen.getByText("Administration")).toBeInTheDocument();
  });

  it("renders all three tabs", () => {
    renderPage();
    expect(screen.getByText("Users")).toBeInTheDocument();
    expect(screen.getByText("Pipeline")).toBeInTheDocument();
    expect(screen.getByText("Usage")).toBeInTheDocument();
  });

  it("shows Users tab by default", () => {
    renderPage();
    // Users tab content: has role filter select
    expect(screen.getByText("No users found")).toBeInTheDocument();
  });

  it("switches to Pipeline tab", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Pipeline"));
    expect(screen.getByText("Data Source Health")).toBeInTheDocument();
  });

  it("switches to Usage tab", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Usage"));
    expect(screen.getByText("Select a user")).toBeInTheDocument();
  });
});
