import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import type { AxiosResponse, InternalAxiosRequestConfig } from "axios";

// Mock the apiClient module so interceptors.*.use are spies
const requestUseSpy = vi.fn();
const responseUseSpy = vi.fn();

vi.mock("@/api/client", () => ({
  apiClient: {
    interceptors: {
      request: { use: requestUseSpy },
      response: { use: responseUseSpy },
    },
  },
}));

describe("initApiInterceptor", () => {
  let requestHandler: (config: InternalAxiosRequestConfig) => InternalAxiosRequestConfig;
  let responseSuccessHandler: (response: AxiosResponse) => AxiosResponse;
  let responseErrorHandler: (error: unknown) => Promise<never>;

  beforeEach(async () => {
    vi.resetModules();
    requestUseSpy.mockClear();
    responseUseSpy.mockClear();

    const { initApiInterceptor } = await import("./apiInterceptor");
    initApiInterceptor();

    requestHandler = requestUseSpy.mock.calls[0]![0];
    responseSuccessHandler = responseUseSpy.mock.calls[0]![0];
    responseErrorHandler = responseUseSpy.mock.calls[0]![1];
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  describe("idempotence guard", () => {
    it("registers interceptors only once across multiple calls", async () => {
      const { initApiInterceptor } = await import("./apiInterceptor");
      initApiInterceptor();
      initApiInterceptor();

      // Only one call from beforeEach -- subsequent calls are no-ops
      expect(requestUseSpy).toHaveBeenCalledTimes(1);
      expect(responseUseSpy).toHaveBeenCalledTimes(1);
    });
  });

  describe("request interceptor", () => {
    it("records startTime on config via WeakMap and returns config", () => {
      const config = { method: "get", url: "/test" } as InternalAxiosRequestConfig;
      const result = requestHandler(config);
      expect(result).toBe(config);
    });
  });

  describe("response success interceptor", () => {
    let debugSpy: ReturnType<typeof vi.spyOn>;

    beforeEach(() => {
      debugSpy = vi.spyOn(console, "debug").mockImplementation(() => {});
    });

    afterEach(() => {
      debugSpy.mockRestore();
    });

    it("DEV: calls console.debug with [API] pattern", () => {
      vi.stubEnv("DEV", true);

      const config = { method: "get", url: "/items" } as InternalAxiosRequestConfig;
      // Trigger request handler first to set meta
      requestHandler(config);

      const response = {
        config,
        status: 200,
        headers: { "x-request-id": "abc-123" },
      } as unknown as AxiosResponse;

      const result = responseSuccessHandler(response);

      expect(result).toBe(response);
      expect(debugSpy).toHaveBeenCalledWith(
        "[API] %s %s %d %sms%s",
        "GET",
        "/items",
        200,
        expect.stringMatching(/^\d+\.\d$/),
        " [abc-123]",
      );
    });

    it("PROD: no console.debug", () => {
      vi.stubEnv("DEV", false);

      const config = { method: "get", url: "/items" } as InternalAxiosRequestConfig;
      requestHandler(config);

      const response = {
        config,
        status: 200,
        headers: {},
      } as unknown as AxiosResponse;

      responseSuccessHandler(response);
      expect(debugSpy).not.toHaveBeenCalled();
    });
  });

  describe("response error interceptor", () => {
    let debugSpy: ReturnType<typeof vi.spyOn>;
    let warnSpy: ReturnType<typeof vi.spyOn>;

    beforeEach(() => {
      debugSpy = vi.spyOn(console, "debug").mockImplementation(() => {});
      warnSpy = vi.spyOn(console, "warn").mockImplementation(() => {});
    });

    afterEach(() => {
      debugSpy.mockRestore();
      warnSpy.mockRestore();
    });

    it("error.response exists: logs via logResponse then rejects", async () => {
      vi.stubEnv("DEV", true);

      const config = { method: "post", url: "/data" } as InternalAxiosRequestConfig;
      requestHandler(config);

      const error = {
        response: { config, status: 500, headers: {} } as unknown as AxiosResponse,
        config,
      };

      await expect(responseErrorHandler(error)).rejects.toBe(error);
      expect(debugSpy).toHaveBeenCalledWith(
        "[API] %s %s %d %sms%s",
        "POST",
        "/data",
        500,
        expect.any(String),
        "",
      );
    });

    it("no error.response + DEV: console.warn with network error", async () => {
      vi.stubEnv("DEV", true);

      const error = {
        config: { method: "delete", url: "/resource" },
      };

      await expect(responseErrorHandler(error)).rejects.toBe(error);
      expect(warnSpy).toHaveBeenCalledWith(
        "[API] %s %s -- Network error",
        "DELETE",
        "/resource",
      );
    });

    it("no error.response + PROD: no console.warn", async () => {
      vi.stubEnv("DEV", false);

      const error = { config: { method: "get", url: "/x" } };

      await expect(responseErrorHandler(error)).rejects.toBe(error);
      expect(warnSpy).not.toHaveBeenCalled();
    });

    it("no error.response + DEV: method/url undefined falls back to '?'", async () => {
      vi.stubEnv("DEV", true);

      const error = { config: {} };

      await expect(responseErrorHandler(error)).rejects.toBe(error);
      expect(warnSpy).toHaveBeenCalledWith(
        "[API] %s %s -- Network error",
        "?",
        "?",
      );
    });
  });

  describe("logResponse details", () => {
    let debugSpy: ReturnType<typeof vi.spyOn>;

    beforeEach(() => {
      vi.stubEnv("DEV", true);
      debugSpy = vi.spyOn(console, "debug").mockImplementation(() => {});
    });

    afterEach(() => {
      debugSpy.mockRestore();
    });

    it("meta missing: duration shows '?'", () => {
      // Do NOT call requestHandler -- no meta recorded
      const config = { method: "get", url: "/no-meta" } as InternalAxiosRequestConfig;
      const response = {
        config,
        status: 200,
        headers: {},
      } as unknown as AxiosResponse;

      responseSuccessHandler(response);

      expect(debugSpy).toHaveBeenCalledWith(
        "[API] %s %s %d %sms%s",
        "GET",
        "/no-meta",
        200,
        "?",
        "",
      );
    });

    it("x-request-id present: includes [correlationId]", () => {
      const config = { method: "get", url: "/corr" } as InternalAxiosRequestConfig;
      requestHandler(config);

      const response = {
        config,
        status: 200,
        headers: { "x-request-id": "req-xyz" },
      } as unknown as AxiosResponse;

      responseSuccessHandler(response);

      expect(debugSpy).toHaveBeenCalledWith(
        expect.any(String),
        expect.any(String),
        expect.any(String),
        expect.any(Number),
        expect.any(String),
        " [req-xyz]",
      );
    });

    it("x-request-id absent: no brackets in output", () => {
      const config = { method: "get", url: "/no-corr" } as InternalAxiosRequestConfig;
      requestHandler(config);

      const response = {
        config,
        status: 200,
        headers: {},
      } as unknown as AxiosResponse;

      responseSuccessHandler(response);

      expect(debugSpy).toHaveBeenCalledWith(
        expect.any(String),
        expect.any(String),
        expect.any(String),
        expect.any(Number),
        expect.any(String),
        "",
      );
    });

    it("method/url undefined: falls back to '?'", () => {
      const config = {} as InternalAxiosRequestConfig;
      const response = {
        config,
        status: 404,
        headers: {},
      } as unknown as AxiosResponse;

      responseSuccessHandler(response);

      expect(debugSpy).toHaveBeenCalledWith(
        "[API] %s %s %d %sms%s",
        "?",
        "?",
        404,
        "?",
        "",
      );
    });
  });
});
