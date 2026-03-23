import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";
import { apiClient } from "@/api/client";
import { settingsKeys } from "./keys";
import { useExportData, useDeleteAccount, useCancelDeletion, useUpdateProfile } from "./hooks";

vi.mock("@/api/client", () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
  },
}));

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return createElement(QueryClientProvider, { client: queryClient }, children);
  };
}

describe("settingsKeys", () => {
  it("produces correct key hierarchy", () => {
    expect(settingsKeys.all).toEqual(["settings"]);
  });
});

describe("useExportData", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls GET /auth/export", async () => {
    const mockData = { profile: { email: "test@test.com" } };
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockData });

    const { result } = renderHook(() => useExportData(), { wrapper: createWrapper() });
    result.current.mutate();
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.get).toHaveBeenCalledWith("/auth/export");
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useDeleteAccount", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls POST /auth/delete-account", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

    const { result } = renderHook(() => useDeleteAccount(), { wrapper: createWrapper() });
    result.current.mutate();
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/auth/delete-account");
  });
});

describe("useCancelDeletion", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls POST /auth/cancel-deletion", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

    const { result } = renderHook(() => useCancelDeletion(), { wrapper: createWrapper() });
    result.current.mutate();
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.post).toHaveBeenCalledWith("/auth/cancel-deletion");
  });
});

describe("useUpdateProfile", () => {
  beforeEach(() => vi.clearAllMocks());

  it("calls PATCH /auth/profile", async () => {
    vi.mocked(apiClient.patch).mockResolvedValue({ data: { newsletter_opt_in: true } });

    const { result } = renderHook(() => useUpdateProfile(), { wrapper: createWrapper() });
    result.current.mutate({ newsletter_opt_in: true });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(apiClient.patch).toHaveBeenCalledWith("/auth/profile", { newsletter_opt_in: true });
  });
});
