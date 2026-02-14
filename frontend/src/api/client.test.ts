import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import type { AxiosError, InternalAxiosRequestConfig } from "axios";

// Mock auth store before importing client
const mockGetState = vi.fn();
vi.mock("@/store/auth", () => ({
  useAuthStore: {
    getState: () => mockGetState(),
  },
}));

type ReqHandler = { fulfilled: (config: InternalAxiosRequestConfig) => InternalAxiosRequestConfig };
type ResHandler = {
  fulfilled: (response: unknown) => unknown;
  rejected: (error: unknown) => Promise<unknown>;
};

function getReqInterceptor(client: { interceptors: { request: unknown } }) {
  return (client.interceptors.request as { handlers: ReqHandler[] }).handlers[0]!;
}

function getResInterceptor(client: { interceptors: { response: unknown } }) {
  return (client.interceptors.response as { handlers: ResHandler[] }).handlers[0]!;
}

describe("API Client", () => {
  let apiClient: typeof import("@/api/client").apiClient;
  let AxiosHeaders: typeof import("axios").AxiosHeaders;
  const mockAdapter = vi.fn();

  beforeEach(async () => {
    vi.resetModules();
    mockGetState.mockReturnValue({
      tokens: null,
      setTokens: vi.fn(),
      clearAuth: vi.fn(),
    });
    const mod = await import("@/api/client");
    apiClient = mod.apiClient;
    AxiosHeaders = (await import("axios")).AxiosHeaders;

    // Replace adapter to prevent real HTTP requests
    mockAdapter.mockResolvedValue({ data: {}, status: 200, statusText: "OK", headers: {}, config: {} });
    apiClient.defaults.adapter = mockAdapter;
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  function makeConfig(url = "/some-endpoint"): InternalAxiosRequestConfig {
    return { url, headers: new AxiosHeaders() } as InternalAxiosRequestConfig;
  }

  function make401(url = "/some-endpoint"): Partial<AxiosError> {
    return {
      response: { status: 401, data: {}, headers: {}, statusText: "Unauthorized", config: makeConfig() },
      config: makeConfig(url),
    };
  }

  it("has baseURL /api/v1", () => {
    expect(apiClient.defaults.baseURL).toBe("/api/v1");
  });

  it("injects Bearer token when tokens exist", () => {
    mockGetState.mockReturnValue({
      tokens: { access_token: "test-token", refresh_token: "ref", token_type: "bearer" as const },
      setTokens: vi.fn(),
      clearAuth: vi.fn(),
    });

    const config = makeConfig();
    const result = getReqInterceptor(apiClient).fulfilled(config);
    expect(result.headers.Authorization).toBe("Bearer test-token");
  });

  it("does not inject token when no tokens", () => {
    const config = makeConfig();
    const result = getReqInterceptor(apiClient).fulfilled(config);
    expect(result.headers.Authorization).toBeUndefined();
  });

  it("passes through 2xx responses", () => {
    const response = { data: { ok: true }, status: 200 };
    const result = getResInterceptor(apiClient).fulfilled(response);
    expect(result).toEqual(response);
  });

  it("attempts refresh on 401", async () => {
    const setTokens = vi.fn();
    mockGetState.mockReturnValue({
      tokens: { access_token: "old", refresh_token: "ref-token", token_type: "bearer" as const },
      setTokens,
      clearAuth: vi.fn(),
    });

    const refreshData = { access_token: "new-token", refresh_token: "new-ref", token_type: "bearer" };
    const mockPost = vi.fn().mockResolvedValue({ data: refreshData });
    vi.spyOn(apiClient, "post").mockImplementation(mockPost);

    await getResInterceptor(apiClient).rejected(make401());
    expect(mockPost).toHaveBeenCalledWith("/auth/refresh", { refresh_token: "ref-token" });
    expect(setTokens).toHaveBeenCalledWith(refreshData);
  });

  it("clears auth when refresh fails", async () => {
    const clearAuth = vi.fn();
    mockGetState.mockReturnValue({
      tokens: { access_token: "old", refresh_token: "ref-token", token_type: "bearer" as const },
      setTokens: vi.fn(),
      clearAuth,
    });

    vi.spyOn(apiClient, "post").mockRejectedValue(new Error("refresh failed"));

    await expect(getResInterceptor(apiClient).rejected(make401())).rejects.toThrow();
    expect(clearAuth).toHaveBeenCalled();
  });

  it("does not refresh for auth endpoints", async () => {
    mockGetState.mockReturnValue({
      tokens: { access_token: "old", refresh_token: "ref", token_type: "bearer" as const },
      setTokens: vi.fn(),
      clearAuth: vi.fn(),
    });

    const mockPost = vi.fn();
    vi.spyOn(apiClient, "post").mockImplementation(mockPost);

    for (const url of ["/auth/login", "/auth/register", "/auth/refresh"]) {
      await expect(getResInterceptor(apiClient).rejected(make401(url))).rejects.toBeDefined();
    }

    expect(mockPost).not.toHaveBeenCalled();
  });

  it("rejects non-401 errors without refresh attempt", async () => {
    const error: Partial<AxiosError> = {
      response: { status: 500, data: {}, headers: {}, statusText: "Server Error", config: makeConfig() },
      config: makeConfig(),
    };

    const mockPost = vi.fn();
    vi.spyOn(apiClient, "post").mockImplementation(mockPost);

    await expect(getResInterceptor(apiClient).rejected(error)).rejects.toBeDefined();
    expect(mockPost).not.toHaveBeenCalled();
  });

  it("queues concurrent 401s with a single refresh", async () => {
    const setTokens = vi.fn();
    mockGetState.mockReturnValue({
      tokens: { access_token: "old", refresh_token: "ref", token_type: "bearer" as const },
      setTokens,
      clearAuth: vi.fn(),
    });

    let resolveRefresh: (value: unknown) => void;
    const refreshPromise = new Promise((resolve) => {
      resolveRefresh = resolve;
    });

    const mockPost = vi.fn().mockReturnValue(refreshPromise);
    vi.spyOn(apiClient, "post").mockImplementation(mockPost);

    // Fire two 401s concurrently
    const p1 = getResInterceptor(apiClient).rejected(make401());
    const p2 = getResInterceptor(apiClient).rejected(make401());

    // Resolve the single refresh
    resolveRefresh!({
      data: { access_token: "new", refresh_token: "new-ref", token_type: "bearer" },
    });

    await Promise.all([p1, p2]);

    // Only one refresh call
    expect(mockPost).toHaveBeenCalledTimes(1);
  });
});
