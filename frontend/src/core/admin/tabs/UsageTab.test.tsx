import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import UsageTab from "./UsageTab";

vi.mock("../api", () => ({
  useUsers: () => ({
    data: {
      users: [
        { id: "user-1", email: "alice@test.com", role: "admin", is_active: true, created_at: "2026-01-01" },
        { id: "user-2", email: "bob@test.com", role: "user", is_active: true, created_at: "2026-01-02" },
      ],
      total: 2,
    },
  }),
  useUserUsage: vi.fn((userId: string) => {
    if (!userId) return { data: null, isLoading: false };
    return {
      data: {
        modules: {
          cosmic_queries: { daily: 10, monthly: 200 },
          launch_risk: { daily: 2, monthly: 30 },
        },
      },
      isLoading: false,
    };
  }),
}));

function renderTab() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <I18nextProvider i18n={testI18n}>
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <UsageTab />
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

describe("UsageTab", () => {
  it("renders user select with placeholder", () => {
    renderTab();
    expect(screen.getByText("Select a user")).toBeInTheDocument();
  });

  it("renders user options", () => {
    renderTab();
    expect(screen.getByText("alice@test.com")).toBeInTheDocument();
    expect(screen.getByText("bob@test.com")).toBeInTheDocument();
  });

  it("shows usage table after selecting user", async () => {
    const user = userEvent.setup();
    renderTab();
    await user.selectOptions(screen.getByRole("combobox"), "user-1");
    expect(screen.getByText("cosmic_queries")).toBeInTheDocument();
    expect(screen.getByText("launch_risk")).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();
    expect(screen.getByText("200")).toBeInTheDocument();
  });

  it("does not show table without selection", () => {
    renderTab();
    expect(screen.queryByText("Module")).not.toBeInTheDocument();
  });
});
