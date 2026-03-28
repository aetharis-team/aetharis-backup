import { describe, it, expect, vi, beforeEach, afterEach, type MockInstance } from "vitest";
import type { AxiosAdapter, AxiosResponse, InternalAxiosRequestConfig } from "axios";
import i18n from "@/core/i18n/i18n";
import { apiClient, sessionHandler } from "./client";
import { useAuthStore } from "@/store/auth";

// Tests use the real Zustand store to avoid vi.mock("@/store/auth") which
// triggers a circular resolution OOM (client -> auth -> client) in vitest.
// State is reset in afterEach.

function makeAdapter(
  handler: (config: InternalAxiosRequestConfig) => Promise<AxiosResponse>,
): AxiosAdapter {
  return (config) => handler(config);
}

function make401Error(config: InternalAxiosRequestConfig) {
  return Object.assign(new Error("Request failed with status code 401"), {
    response: { status: 401, data: {}, headers: {}, config },
    config,
    isAxiosError: true,
  });
}

describe("apiClient -- baseline", () => {
  it("uses /api/v1 as default baseURL", () => {
    expect(apiClient.defaults.baseURL).toBe("/api/v1");
  });

  it("sends cookies with requests (withCredentials)", () => {
    expect(apiClient.defaults.withCredentials).toBe(true);
  });
});

describe("apiClient -- Accept-Language header (#541)", () => {
  let savedAdapter: AxiosAdapter | undefined;

  beforeEach(() => {
    savedAdapter = apiClient.defaults.adapter as AxiosAdapter | undefined;
    useAuthStore.setState({ accessToken: "tok", user: null });
  });

  afterEach(() => {
    apiClient.defaults.adapter = savedAdapter;
    useAuthStore.setState({ accessToken: null, user: null });
  });

  it("sends Accept-Language from i18n.language", async () => {
    let capturedLang: string | undefined;

    apiClient.defaults.adapter = makeAdapter(async (config) => {
      capturedLang = config.headers?.["Accept-Language"] as string | undefined;
      return { data: {}, status: 200, statusText: "OK", headers: {}, config };
    });

    // i18n.language defaults to "en" in test env (fallbackLng)
    await apiClient.get("/test");
    expect(capturedLang).toBe(i18n.language?.substring(0, 2) ?? "en");
  });

  it("sends 'fr' when i18n.language is 'fr'", async () => {
    let capturedLang: string | undefined;
    const originalLang = i18n.language;

    apiClient.defaults.adapter = makeAdapter(async (config) => {
      capturedLang = config.headers?.["Accept-Language"] as string | undefined;
      return { data: {}, status: 200, statusText: "OK", headers: {}, config };
    });

    await i18n.changeLanguage("fr");
    await apiClient.get("/test");
    expect(capturedLang).toBe("fr");

    // Restore
    await i18n.changeLanguage(originalLang);
  });
});

describe("apiClient -- refresh 401 handling (Fix 1)", () => {
  let savedAdapter: AxiosAdapter | undefined;
  let savedOnExpired: () => void;
  let sessionExpiredMock: MockInstance<() => void> & (() => void);

  beforeEach(() => {
    savedAdapter = apiClient.defaults.adapter as AxiosAdapter | undefined;
    savedOnExpired = sessionHandler.onExpired;
    sessionExpiredMock = vi.fn() as MockInstance<() => void> & (() => void);
    sessionHandler.onExpired = sessionExpiredMock;
    useAuthStore.setState({ accessToken: "current-token", user: null });
  });

  afterEach(() => {
    apiClient.defaults.adapter = savedAdapter;
    sessionHandler.onExpired = savedOnExpired;
    useAuthStore.setState({ accessToken: null, user: null });
    vi.clearAllMocks();
  });

  it("regression_ISSUE27A: clears auth state and calls sessionHandler.onExpired when /auth/refresh returns 401", async () => {
    let firstProtectedCall = true;

    apiClient.defaults.adapter = makeAdapter(async (config) => {
      const url = config.url ?? "";

      if (url.includes("/auth/refresh")) {
        throw make401Error(config);
      }

      if (url.includes("/protected") && firstProtectedCall) {
        firstProtectedCall = false;
        throw make401Error(config);
      }

      return { data: {}, status: 200, statusText: "OK", headers: {}, config };
    });

    await expect(apiClient.get("/protected")).rejects.toThrow();

    expect(sessionExpiredMock).toHaveBeenCalledTimes(1);
    expect(useAuthStore.getState().accessToken).toBeNull();
    expect(useAuthStore.getState().user).toBeNull();
  });

  it("regression_ISSUE27A: does not retry original request when refresh returns 401", async () => {
    const calls: string[] = [];

    apiClient.defaults.adapter = makeAdapter(async (config) => {
      const url = config.url ?? "";
      calls.push(url);
      throw make401Error(config);
    });

    await expect(apiClient.get("/protected")).rejects.toThrow();

    const protectedCalls = calls.filter((u) => u.includes("/protected"));
    const refreshCalls = calls.filter((u) => u.includes("/auth/refresh"));
    // /protected called once -> interceptor -> /auth/refresh called once -> fails
    // -> sessionHandler.onExpired called, no retry of /protected
    expect(protectedCalls).toHaveLength(1);
    expect(refreshCalls).toHaveLength(1);
  });
});

describe("apiClient -- concurrent refresh serialization (Fix 2)", () => {
  let savedAdapter: AxiosAdapter | undefined;
  let savedOnExpired: () => void;

  beforeEach(() => {
    savedAdapter = apiClient.defaults.adapter as AxiosAdapter | undefined;
    savedOnExpired = sessionHandler.onExpired;
    sessionHandler.onExpired = vi.fn();
    useAuthStore.setState({ accessToken: "current-token", user: null });
  });

  afterEach(() => {
    apiClient.defaults.adapter = savedAdapter;
    sessionHandler.onExpired = savedOnExpired;
    useAuthStore.setState({ accessToken: null, user: null });
    vi.clearAllMocks();
  });

  it("regression_ISSUE27A: concurrent 401s trigger only one /auth/refresh call", async () => {
    let refreshCallCount = 0;
    let resolveRefresh!: (value: AxiosResponse) => void;
    const refreshGate = new Promise<AxiosResponse>((resolve) => {
      resolveRefresh = resolve;
    });

    apiClient.defaults.adapter = makeAdapter(async (config) => {
      const url = config.url ?? "";
      const authHeader = (config.headers?.Authorization as string) ?? "";

      if (url.includes("/auth/refresh")) {
        refreshCallCount++;
        return refreshGate;
      }

      if (url.includes("/protected")) {
        // Fail only when using the old token; succeed when retried with the new token
        if (authHeader.includes("new-token")) {
          return { data: { ok: true }, status: 200, statusText: "OK", headers: {}, config };
        }
        throw make401Error(config);
      }

      return { data: { ok: true }, status: 200, statusText: "OK", headers: {}, config };
    });

    const p1 = apiClient.get("/protected");
    const p2 = apiClient.get("/protected");
    const p3 = apiClient.get("/protected");

    // Let the interceptors register all three in the queue
    await new Promise((r) => setTimeout(r, 10));

    resolveRefresh({
      data: { access_token: "new-token" },
      status: 200,
      statusText: "OK",
      headers: {},
      config: {} as InternalAxiosRequestConfig,
    });

    const results = await Promise.allSettled([p1, p2, p3]);

    // Only one refresh call regardless of three concurrent 401s
    expect(refreshCallCount).toBe(1);
    // All three requests should eventually succeed after token refresh
    expect(results.every((r) => r.status === "fulfilled")).toBe(true);
  });
});
