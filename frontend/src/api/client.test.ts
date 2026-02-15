import { describe, it, expect } from "vitest";
import { apiClient } from "./client";

describe("apiClient", () => {
  it("uses /api/v1 as default baseURL", () => {
    expect(apiClient.defaults.baseURL).toBe("/api/v1");
  });

  it("sends cookies with requests (withCredentials)", () => {
    expect(apiClient.defaults.withCredentials).toBe(true);
  });
});
