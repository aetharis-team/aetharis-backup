/**
 * Global error reporter -- captures unhandled JS errors and promise rejections.
 * In development, sends them to the backend debug endpoint.
 */

import { apiClient } from "@/api/client";

const isDev = import.meta.env.DEV;

interface ClientError {
  message: string;
  source?: string;
  lineno?: number;
  colno?: number;
  stack?: string;
  type: "error" | "unhandledrejection";
  timestamp: string;
  url: string;
  userAgent: string;
}

function reportError(error: ClientError): void {
  // Always log to console
  console.error(
    `[ErrorReporter] ${error.type}: ${error.message}`,
    error.stack ? `\n${error.stack}` : "",
  );

  // In dev, send to backend via apiClient (auth interceptor injects Bearer token)
  if (isDev) {
    apiClient.post("/debug/client-errors", error).catch(() => {
      console.warn("[ErrorReporter] Failed to send error report");
    });
  }
}

export function report(err: unknown): void {
  const e = err instanceof Error ? err : new Error(String(err));
  reportError({
    message: e.message,
    stack: e.stack,
    type: "error",
    timestamp: new Date().toISOString(),
    url: window.location.href,
    userAgent: navigator.userAgent,
  });
}

export function initErrorReporter(): void {
  window.addEventListener("error", (event: ErrorEvent) => {
    reportError({
      message: event.error?.message ?? event.message,
      source: event.filename,
      lineno: event.lineno,
      colno: event.colno,
      stack: event.error?.stack,
      type: "error",
      timestamp: new Date().toISOString(),
      url: window.location.href,
      userAgent: navigator.userAgent,
    });
  });

  window.addEventListener("unhandledrejection", (event: PromiseRejectionEvent) => {
    const reason = event.reason;
    reportError({
      message: reason?.message ?? String(reason),
      stack: reason?.stack,
      type: "unhandledrejection",
      timestamp: new Date().toISOString(),
      url: window.location.href,
      userAgent: navigator.userAgent,
    });
  });
}
