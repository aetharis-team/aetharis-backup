import { describe, it, expect, beforeEach, vi } from "vitest";

describe("initApiInterceptor", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("regression_ISSUE28A: calling initApiInterceptor multiple times registers interceptors only once", async () => {
    const { apiClient } = await import("@/api/client");
    const { initApiInterceptor } = await import("./apiInterceptor");

    // Capture handler count before any calls
    // @ts-expect-error -- accessing internal handler list
    const requestBefore: number = apiClient.interceptors.request.handlers.filter(Boolean).length;
    // @ts-expect-error -- accessing internal handler list
    const responseBefore: number = apiClient.interceptors.response.handlers.filter(Boolean).length;

    initApiInterceptor();
    initApiInterceptor();
    initApiInterceptor();

    // @ts-expect-error -- accessing internal handler list
    const requestAfter: number = apiClient.interceptors.request.handlers.filter(Boolean).length;
    // @ts-expect-error -- accessing internal handler list
    const responseAfter: number = apiClient.interceptors.response.handlers.filter(Boolean).length;

    // Despite 3 calls, each interceptor type should be registered exactly once
    expect(requestAfter).toBe(requestBefore + 1);
    expect(responseAfter).toBe(responseBefore + 1);
  });
});
