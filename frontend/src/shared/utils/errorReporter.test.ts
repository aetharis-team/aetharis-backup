import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { apiClient } from "@/api/client";

vi.mock("@/api/client", () => ({
  apiClient: {
    post: vi.fn().mockResolvedValue({ data: {} }),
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

// Track event listeners so we can clean up between tests (initErrorReporter
// adds window listeners that cannot be removed otherwise).
const trackedListeners: Array<{ type: string; fn: EventListenerOrEventListenerObject }> = [];
const originalAddEventListener = window.addEventListener.bind(window);

describe("errorReporter", () => {
  let consoleErrorSpy: ReturnType<typeof vi.spyOn>;
  let consoleWarnSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    consoleErrorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    consoleWarnSpy = vi.spyOn(console, "warn").mockImplementation(() => {});
    vi.clearAllMocks();

    vi.spyOn(window, "addEventListener").mockImplementation(
      (type: string, fn: EventListenerOrEventListenerObject, options?: boolean | AddEventListenerOptions) => {
        trackedListeners.push({ type, fn });
        originalAddEventListener(type, fn, options);
      },
    );
  });

  afterEach(() => {
    consoleErrorSpy.mockRestore();
    consoleWarnSpy.mockRestore();
    // Remove all listeners registered by initErrorReporter
    for (const { type, fn } of trackedListeners) {
      window.removeEventListener(type, fn);
    }
    trackedListeners.length = 0;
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

  describe("report() direct calls", () => {
    beforeEach(() => {
      vi.stubEnv("DEV", true);
      vi.resetModules();
    });

    afterEach(() => {
      vi.unstubAllEnvs();
    });

    it("Error instance: uses err.message and err.stack", async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

      const { report } = await import("./errorReporter");
      const err = new Error("direct error");
      report(err);

      await Promise.resolve();

      expect(apiClient.post).toHaveBeenCalledWith(
        "/debug/client-errors",
        expect.objectContaining({
          message: "direct error",
          stack: expect.stringContaining("direct error"),
          type: "error",
        }),
      );
    });

    it("non-Error value (string): wraps via new Error(String(err))", async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

      const { report } = await import("./errorReporter");
      report("string failure");

      await Promise.resolve();

      expect(apiClient.post).toHaveBeenCalledWith(
        "/debug/client-errors",
        expect.objectContaining({
          message: "string failure",
          type: "error",
        }),
      );
    });
  });

  describe("prod mode (!isDev)", () => {
    beforeEach(() => {
      vi.stubEnv("DEV", false);
      vi.resetModules();
    });

    afterEach(() => {
      vi.unstubAllEnvs();
    });

    it("report(): console.error called, apiClient.post NOT called", async () => {
      const { report } = await import("./errorReporter");
      report(new Error("prod error"));

      await Promise.resolve();

      expect(consoleErrorSpy).toHaveBeenCalledWith(
        expect.stringContaining("[ErrorReporter]"),
        expect.any(String),
      );
      expect(apiClient.post).not.toHaveBeenCalled();
    });

    it("initErrorReporter + error event: logs but no POST", async () => {
      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      window.dispatchEvent(
        new ErrorEvent("error", { message: "prod event", error: new Error("prod event") }),
      );

      await Promise.resolve();

      expect(consoleErrorSpy).toHaveBeenCalled();
      expect(apiClient.post).not.toHaveBeenCalled();
    });
  });

  describe("null/undefined edge cases", () => {
    beforeEach(() => {
      vi.stubEnv("DEV", true);
      vi.resetModules();
    });

    afterEach(() => {
      vi.unstubAllEnvs();
    });

    it("error event with event.error = null: falls back to event.message", async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      window.dispatchEvent(
        new ErrorEvent("error", { message: "fallback msg", error: null }),
      );

      await Promise.resolve();

      expect(apiClient.post).toHaveBeenCalledWith(
        "/debug/client-errors",
        expect.objectContaining({
          message: "fallback msg",
          stack: undefined,
        }),
      );
    });

    it("error event with error.stack undefined: stack absent in payload", async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      const err = { message: "no stack" };
      window.dispatchEvent(new ErrorEvent("error", { message: "no stack", error: err }));

      await Promise.resolve();

      expect(apiClient.post).toHaveBeenCalledWith(
        "/debug/client-errors",
        expect.objectContaining({
          message: "no stack",
          stack: undefined,
        }),
      );
    });

    it("unhandledrejection with reason.stack undefined", async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      const reason = { message: "no stack reason" };
      window.dispatchEvent(
        new PromiseRejectionEvent("unhandledrejection", {
          promise: Promise.resolve(),
          reason,
        }),
      );

      await Promise.resolve();

      expect(apiClient.post).toHaveBeenCalledWith(
        "/debug/client-errors",
        expect.objectContaining({
          message: "no stack reason",
          stack: undefined,
        }),
      );
    });

    it("unhandledrejection with non-object reason (string): String(reason) path", async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      window.dispatchEvent(
        new PromiseRejectionEvent("unhandledrejection", {
          promise: Promise.resolve(),
          reason: "raw string rejection",
        }),
      );

      await Promise.resolve();

      expect(apiClient.post).toHaveBeenCalledWith(
        "/debug/client-errors",
        expect.objectContaining({
          message: "raw string rejection",
          stack: undefined,
        }),
      );
    });
  });

  describe("stack formatting in console.error", () => {
    beforeEach(() => {
      vi.stubEnv("DEV", true);
      vi.resetModules();
    });

    afterEach(() => {
      vi.unstubAllEnvs();
    });

    it("stack defined: second arg is newline + stack", async () => {
      const { report } = await import("./errorReporter");
      const err = new Error("with stack");

      report(err);

      expect(consoleErrorSpy).toHaveBeenCalledWith(
        "[ErrorReporter] error: with stack",
        expect.stringMatching(/^\n/),
      );
    });

    it("stack undefined: second arg is empty string", async () => {
      // report() wraps non-Error values in new Error(), which always has a stack.
      // To test the stack-undefined branch, use initErrorReporter + error event
      // with event.error = null (so event.error?.stack is undefined).
      const { initErrorReporter } = await import("./errorReporter");
      initErrorReporter();

      window.dispatchEvent(
        new ErrorEvent("error", { message: "no stack", error: null }),
      );

      await Promise.resolve();

      // event.error is null, so stack is undefined -> empty string
      expect(consoleErrorSpy).toHaveBeenCalledWith(
        "[ErrorReporter] error: no stack",
        "",
      );
    });
  });
});
