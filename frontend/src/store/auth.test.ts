import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { useAuthStore } from "./auth";
import type { TokenResponse, UserResponse } from "@/shared/types/api";

// Mock apiClient
vi.mock("@/api/client", () => ({
  apiClient: {
    post: vi.fn(),
    get: vi.fn(),
  },
}));

const mockTokens: TokenResponse = {
  access_token: "access-123",
  refresh_token: "refresh-456",
  token_type: "bearer",
};

const mockUser: UserResponse = {
  id: "user-1",
  email: "test@example.com",
  role: "user",
  is_active: true,
  created_at: "2026-01-01T00:00:00Z",
  consented_at: "2026-01-01T00:00:00Z",
  newsletter_opt_in: false,
  deletion_requested_at: null,
};

describe("Auth Store", () => {
  beforeEach(() => {
    useAuthStore.setState({
      user: null,
      tokens: null,
      isLoading: false,
      error: null,
    });
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("has correct initial state", () => {
    const state = useAuthStore.getState();
    expect(state.user).toBeNull();
    expect(state.tokens).toBeNull();
    expect(state.isLoading).toBe(false);
    expect(state.error).toBeNull();
  });

  it("isAuthenticated is false when no tokens or user", () => {
    expect(useAuthStore.getState().isAuthenticated).toBe(false);
  });

  it("isAuthenticated is true when login succeeds", async () => {
    const { apiClient } = await import("@/api/client");
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockTokens });
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockUser });
    await useAuthStore.getState().login("test@example.com", "password123");
    expect(useAuthStore.getState().isAuthenticated).toBe(true);
  });

  it("isAuthenticated is false when only tokens exist (no user)", () => {
    useAuthStore.getState().setTokens(mockTokens);
    expect(useAuthStore.getState().isAuthenticated).toBe(false);
  });

  it("isPremium is true for premium role", async () => {
    const { apiClient } = await import("@/api/client");
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockTokens });
    vi.mocked(apiClient.get).mockResolvedValue({ data: { ...mockUser, role: "premium" } });
    await useAuthStore.getState().login("test@example.com", "password123");
    expect(useAuthStore.getState().isPremium).toBe(true);
  });

  it("isPremium is true for admin role", async () => {
    const { apiClient } = await import("@/api/client");
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockTokens });
    vi.mocked(apiClient.get).mockResolvedValue({ data: { ...mockUser, role: "admin" } });
    await useAuthStore.getState().login("test@example.com", "password123");
    expect(useAuthStore.getState().isPremium).toBe(true);
  });

  it("isPremium is false for user role", async () => {
    const { apiClient } = await import("@/api/client");
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockTokens });
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockUser });
    await useAuthStore.getState().login("test@example.com", "password123");
    expect(useAuthStore.getState().isPremium).toBe(false);
  });

  it("isAdmin is true only for admin role", async () => {
    const { apiClient } = await import("@/api/client");
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockTokens });
    vi.mocked(apiClient.get).mockResolvedValue({ data: { ...mockUser, role: "admin" } });
    await useAuthStore.getState().login("test@example.com", "password123");
    expect(useAuthStore.getState().isAdmin).toBe(true);

    // After clearAuth, isAdmin resets
    useAuthStore.getState().clearAuth();
    expect(useAuthStore.getState().isAdmin).toBe(false);
  });

  it("login stores tokens and user on success", async () => {
    const { apiClient } = await import("@/api/client");
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockTokens });
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockUser });

    await useAuthStore.getState().login("test@example.com", "password123");

    const state = useAuthStore.getState();
    expect(state.tokens).toEqual(mockTokens);
    expect(state.user).toEqual(mockUser);
    expect(state.isLoading).toBe(false);
    expect(state.error).toBeNull();
  });

  it("login sets isLoading during request", async () => {
    const { apiClient } = await import("@/api/client");
    let resolvePost: (value: unknown) => void;
    vi.mocked(apiClient.post).mockReturnValue(
      new Promise((resolve) => { resolvePost = resolve; }),
    );

    const loginPromise = useAuthStore.getState().login("test@example.com", "password");
    expect(useAuthStore.getState().isLoading).toBe(true);

    vi.mocked(apiClient.get).mockResolvedValue({ data: mockUser });
    resolvePost!({ data: mockTokens });
    await loginPromise;
    expect(useAuthStore.getState().isLoading).toBe(false);
  });

  it("login sets error on failure and clears on retry", async () => {
    const { apiClient } = await import("@/api/client");
    vi.mocked(apiClient.post).mockRejectedValueOnce({
      response: { data: { detail: "Invalid credentials" } },
    });

    await useAuthStore.getState().login("test@example.com", "wrong");
    expect(useAuthStore.getState().error).toBe("Invalid credentials");

    // Clear error on retry
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockTokens });
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockUser });
    await useAuthStore.getState().login("test@example.com", "correct");
    expect(useAuthStore.getState().error).toBeNull();
  });

  it("register calls POST /auth/register", async () => {
    const { apiClient } = await import("@/api/client");
    vi.mocked(apiClient.post).mockResolvedValue({ data: mockUser });

    await useAuthStore.getState().register("test@example.com", "password123", true, false);
    expect(apiClient.post).toHaveBeenCalledWith("/auth/register", {
      email: "test@example.com",
      password: "password123",
      consent: true,
      newsletter_opt_in: false,
    });
  });

  it("logout clears everything", () => {
    useAuthStore.setState({ tokens: mockTokens, user: mockUser });
    useAuthStore.getState().clearAuth();

    const state = useAuthStore.getState();
    expect(state.tokens).toBeNull();
    expect(state.user).toBeNull();
  });

  it("setTokens updates tokens", () => {
    useAuthStore.getState().setTokens(mockTokens);
    expect(useAuthStore.getState().tokens).toEqual(mockTokens);
  });

  it("clearError resets error to null", () => {
    useAuthStore.setState({ error: "some error" });
    expect(useAuthStore.getState().error).toBe("some error");
    useAuthStore.getState().clearError();
    expect(useAuthStore.getState().error).toBeNull();
  });

  it("fetchUser calls GET /auth/me and updates user", async () => {
    const { apiClient } = await import("@/api/client");
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockUser });

    await useAuthStore.getState().fetchUser();
    expect(apiClient.get).toHaveBeenCalledWith("/auth/me");
    expect(useAuthStore.getState().user).toEqual(mockUser);
  });
});
