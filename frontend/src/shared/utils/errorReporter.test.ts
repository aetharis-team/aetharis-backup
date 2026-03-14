import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { apiClient } from "@/api/client";

vi.mock("@/api/client", () => ({
  apiClient: {
    post: vi.fn(),
  },
}));

// jsdom does not expose PromiseRejectionEvent -- define a minimal polyfill
if (typeof PromiseRejectionEvent === "undefined") {
  class PromiseRejectionEventPolyfill extends Event {
    reason: unknown;
    promise: Promise<unknown>;
    constructor(type: string, init: { reason: unknown; promise: Promise<unknown> }) {
      super(type);
      this.reason = init.reason;
      this.promise = init.promise;
    }
  }
  (globalThis as unknown as Record<string, unknown>).PromiseRejectionEvent =
    PromiseRejectionEventPolyfill;
}

describe("errorReporter", () => {
  let consoleErrorSpy: ReturnType<typeof vi.spyOn>;
  let consoleWarnSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    consoleErrorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    consoleWarnSpy = vi.spyOn(console, "warn").mockImplementation(() => {});
    vi.clearAllMocks();
  });

  afterEach(() => {
    consoleErrorSpy.mockRestore();
    consoleWarnSpy.mockRestore();
  });

  describe("dev mode -- apiClient.post is used", () => {
    beforeEach(() => {
      vi.stubEnv("DEV", true);
      vi.resetModules();
    });

    afterEach(() => {
      vi.unstubAllEnvs();
    });

    it("calls apiClient.post on error event", async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      const err = new Error("Test error");
      const event = new ErrorEvent("error", {
        message: err.message,
        filename: "app.js",
        lineno: 10,
        colno: 5,
        error: err,
      });
      window.dispatchEvent(event);

      await Promise.resolve();

      expect(apiClient.post).toHaveBeenCalledWith(
        "/debug/client-errors",
        expect.objectContaining({
          message: "Test error",
          type: "error",
          source: "app.js",
          lineno: 10,
          colno: 5,
        }),
      );
    });

    it("calls apiClient.post on unhandledrejection event", async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      const reason = new Error("Promise rejected");
      const event = new PromiseRejectionEvent("unhandledrejection", {
        promise: Promise.resolve(),
        reason,
      });
      window.dispatchEvent(event);

      await Promise.resolve();

      expect(apiClient.post).toHaveBeenCalledWith(
        "/debug/client-errors",
        expect.objectContaining({
          message: "Promise rejected",
          type: "unhandledrejection",
        }),
      );
    });

    it("warns to console when apiClient.post rejects (no auth context)", async () => {
      vi.mocked(apiClient.post).mockRejectedValue(new Error("401 Unauthorized"));

      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      const err = new Error("Auth error scenario");
      const event = new ErrorEvent("error", {
        message: err.message,
        error: err,
      });

      // Must not throw synchronously
      expect(() => window.dispatchEvent(event)).not.toThrow();

      // Flush microtasks -- rejection is caught by .catch() and logged as warn
      await new Promise((r) => setTimeout(r, 0));

      // console.error called for the original error
      expect(consoleErrorSpy).toHaveBeenCalledWith(
        expect.stringContaining("[ErrorReporter]"),
        expect.any(String),
      );

      // console.warn called because the send failed
      expect(consoleWarnSpy).toHaveBeenCalledWith(
        "[ErrorReporter] Failed to send error report",
      );
    });

    it("includes timestamp, url, and userAgent in the payload", async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      const err = new Error("Payload check");
      window.dispatchEvent(new ErrorEvent("error", { message: err.message, error: err }));

      await Promise.resolve();

      expect(apiClient.post).toHaveBeenCalledWith(
        "/debug/client-errors",
        expect.objectContaining({
          timestamp: expect.stringMatching(/^\d{4}-\d{2}-\d{2}T/),
          url: expect.any(String),
          userAgent: expect.any(String),
        }),
      );
    });
  });

  describe("regression: ISSUE-29-A -- fetch() replaced by apiClient", () => {
    beforeEach(() => {
      vi.stubEnv("DEV", true);
      vi.resetModules();
    });

    afterEach(() => {
      vi.unstubAllEnvs();
    });

    it("does not use global fetch for error reporting in dev mode", async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: {} });
      const fetchSpy = vi.spyOn(globalThis, "fetch");

      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      const err = new Error("Regression check");
      window.dispatchEvent(new ErrorEvent("error", { message: err.message, error: err }));

      await Promise.resolve();

      expect(fetchSpy).not.toHaveBeenCalled();
      expect(apiClient.post).toHaveBeenCalledWith("/debug/client-errors", expect.any(Object));

      fetchSpy.mockRestore();
    });
  });
});
