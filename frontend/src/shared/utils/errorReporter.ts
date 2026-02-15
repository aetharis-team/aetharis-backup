/**
 * Global error reporter -- captures unhandled JS errors and promise rejections.
 * In development, sends them to the backend debug endpoint.
 */

const isDev = import.meta.env.DEV;
const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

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

  // In dev, send to backend
  if (isDev) {
    fetch(`${API_BASE}/debug/client-errors`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(error),
    }).catch(() => {
      // Silently ignore -- we don't want error reporting to cause more errors
    });
  }
}

export function initErrorReporter(): void {
  window.onerror = (
    message: string | Event,
    source?: string,
    lineno?: number,
    colno?: number,
    error?: Error,
  ) => {
    reportError({
      message: error?.message ?? String(message),
      source,
      lineno,
      colno,
      stack: error?.stack,
      type: "error",
      timestamp: new Date().toISOString(),
      url: window.location.href,
      userAgent: navigator.userAgent,
    });
  };

  window.onunhandledrejection = (event: PromiseRejectionEvent) => {
    const reason = event.reason;
    reportError({
      message: reason?.message ?? String(reason),
      stack: reason?.stack,
      type: "unhandledrejection",
      timestamp: new Date().toISOString(),
      url: window.location.href,
      userAgent: navigator.userAgent,
    });
  };
}
