import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { createElement, type ReactNode } from "react";
import { testI18n } from "@/test/test-utils";
import { apiClient } from "@/api/client";
import StatusIndicator from "./StatusIndicator";

vi.mock("@/api/client", () => ({
  apiClient: {
    get: vi.fn(),
  },
}));

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return createElement(
      I18nextProvider,
      { i18n: testI18n },
      createElement(QueryClientProvider, { client: queryClient }, children),
    );
  };
}

const mockStatusOk = {
  api: true,
  database: true,
  redis: true,
  llm: { available: true, model: "my-model" },
  sources: [
    { name: "spacetrack", healthy: true },
    { name: "celestrak", healthy: true },
  ],
};

const mockStatusDegraded = {
  api: true,
  database: true,
  redis: true,
  llm: { available: false, model: null },
  sources: [{ name: "spacetrack", healthy: true }],
};

const mockStatusError = {
  api: true,
  database: false,
  redis: true,
  llm: { available: true, model: null },
  sources: [],
};

describe("StatusIndicator", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders a status dot", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockStatusOk });

    render(<StatusIndicator />, { wrapper: createWrapper() });

    expect(screen.getByTestId("status-indicator")).toBeInTheDocument();
    expect(screen.getByTestId("status-dot")).toBeInTheDocument();
  });

  it("shows green dot when all systems ok", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockStatusOk });

    render(<StatusIndicator />, { wrapper: createWrapper() });

    await waitFor(() => {
      expect(screen.getByTestId("status-dot")).toHaveAttribute("data-status", "ok");
    });
  });

  it("shows amber dot when degraded", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockStatusDegraded });

    render(<StatusIndicator />, { wrapper: createWrapper() });

    await waitFor(() => {
      expect(screen.getByTestId("status-dot")).toHaveAttribute("data-status", "degraded");
    });
  });

  it("shows red dot when error", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockStatusError });

    render(<StatusIndicator />, { wrapper: createWrapper() });

    await waitFor(() => {
      expect(screen.getByTestId("status-dot")).toHaveAttribute("data-status", "error");
    });
  });

  it("opens dropdown on click and shows services", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockStatusOk });
    const user = userEvent.setup();

    render(<StatusIndicator />, { wrapper: createWrapper() });

    await waitFor(() => {
      expect(screen.getByTestId("status-dot")).toHaveAttribute("data-status", "ok");
    });

    await user.click(screen.getByRole("button"));

    expect(screen.getByTestId("status-dropdown")).toBeInTheDocument();
  });

  it("does not show dropdown when data not yet loaded", () => {
    vi.mocked(apiClient.get).mockImplementation(() => new Promise(() => {}));

    render(<StatusIndicator />, { wrapper: createWrapper() });

    // Dropdown should not appear with no data
    expect(screen.queryByTestId("status-dropdown")).not.toBeInTheDocument();
  });
});
