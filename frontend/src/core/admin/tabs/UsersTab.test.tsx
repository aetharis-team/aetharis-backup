import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import UsersTab from "./UsersTab";
import { useUsers } from "../hooks";

const mockMutate = vi.fn();

vi.mock("../hooks", () => ({
  useUsers: vi.fn(() => ({
    data: {
      users: [
        { id: "1", email: "alice@test.com", role: "admin", is_active: true, created_at: "2026-01-01T00:00:00Z" },
        { id: "2", email: "bob@test.com", role: "user", is_active: true, created_at: "2026-01-02T00:00:00Z" },
      ],
      total: 2,
    },
    isLoading: false,
  })),
  useUpdateUserRole: () => ({ mutate: mockMutate, isPending: false }),
  useGdprPendingDeletions: vi.fn(() => ({ data: { users: [] }, isLoading: false })),
  usePurgeUser: () => ({ mutate: vi.fn(), isPending: false }),
}));

function renderTab() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <I18nextProvider i18n={testI18n}>
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <UsersTab />
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

describe("UsersTab", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders user emails", () => {
    renderTab();
    expect(screen.getByText("alice@test.com")).toBeInTheDocument();
    expect(screen.getByText("bob@test.com")).toBeInTheDocument();
  });

  it("renders role badges", () => {
    renderTab();
    expect(screen.getByText("admin")).toBeInTheDocument();
    expect(screen.getByText("user")).toBeInTheDocument();
  });

  it("renders role filter", () => {
    renderTab();
    expect(screen.getByText("All roles")).toBeInTheDocument();
  });

  it("renders pagination", () => {
    renderTab();
    expect(screen.getByText("Page 1 of 1")).toBeInTheDocument();
  });

  it("role filter select has accessible aria-label (regression ISSUE-68)", () => {
    renderTab();
    expect(screen.getByRole("combobox", { name: /filter by role/i })).toBeInTheDocument();
  });

  it("change role selects have accessible aria-labels (regression ISSUE-68)", () => {
    renderTab();
    const changeRoleSelects = screen.getAllByRole("combobox", { name: /change role/i });
    expect(changeRoleSelects.length).toBeGreaterThan(0);
  });

  it("renders empty state", () => {
    vi.mocked(useUsers).mockReturnValue({
      data: { users: [], total: 0 },
      isLoading: false,
    } as unknown as ReturnType<typeof useUsers>);
    renderTab();
    expect(screen.getByText("No users found")).toBeInTheDocument();
  });
});
