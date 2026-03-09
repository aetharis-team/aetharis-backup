/**
 * API debug interceptor -- logs all HTTP requests with timing and correlation IDs.
 * Attaches to the existing axios apiClient.
 */

import { apiClient } from "@/api/client";
import type {
  AxiosResponse,
  InternalAxiosRequestConfig,
} from "axios";

interface RequestMeta {
  startTime: number;
}

const REQUEST_META = new WeakMap<InternalAxiosRequestConfig, RequestMeta>();

let setupDone = false;

export function initApiInterceptor(): void {
  if (setupDone) return;
  setupDone = true;

  // Request interceptor: record start time + propagate correlation ID
  apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
    REQUEST_META.set(config, { startTime: performance.now() });
    return config;
  });

  // Response interceptor: log request details
  apiClient.interceptors.response.use(
    (response: AxiosResponse) => {
      logResponse(response);
      return response;
    },
    (error) => {
      if (error.response) {
        logResponse(error.response);
      } else if (import.meta.env.DEV) {
        console.warn(
          "[API] %s %s -- Network error",
          error.config?.method?.toUpperCase() ?? "?",
          error.config?.url ?? "?",
        );
      }
      return Promise.reject(error);
    },
  );
}

function logResponse(response: AxiosResponse): void {
  const config = response.config;
  const meta = REQUEST_META.get(config);
  const duration = meta ? (performance.now() - meta.startTime).toFixed(1) : "?";
  const correlationId = response.headers["x-request-id"] ?? "";
  const method = (config.method ?? "?").toUpperCase();
  const url = config.url ?? "?";
  const status = response.status;

  if (import.meta.env.DEV) {
    console.debug(
      "[API] %s %s %d %sms%s",
      method,
      url,
      status,
      duration,
      correlationId ? ` [${correlationId}]` : "",
    );
  }
}
