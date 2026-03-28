import { create, type StateCreator } from "zustand";
import type { LoginResponse, UserResponse } from "@/api/types";
import { apiClient } from "@/api/client";

type PydanticErrorItem = { msg: string };

function extractErrorMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as Partial<PydanticErrorItem>;
    if (typeof first?.msg === "string") return first.msg;
  }
  return "Login failed";
}

interface AuthState {
  user: UserResponse | null;
  accessToken: string | null;
  isLoading: boolean;
  isInitializing: boolean;
  error: string | null;
  isAuthenticated: boolean;
  isPremium: boolean;
  isAdmin: boolean;
}

interface AuthActions {
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, consent: boolean, newsletterOptIn?: boolean) => Promise<void>;
  fetchUser: () => Promise<void>;
  logout: () => Promise<void>;
  checkSession: () => Promise<void>;
  clearAuth: () => void;
  clearError: () => void;
}

type AuthStore = AuthState & AuthActions;

function computeGetters(state: Pick<AuthState, "user" | "accessToken">) {
  const hasAuth = !!(state.accessToken && state.user);
  const role = state.user?.role;
  return {
    isAuthenticated: hasAuth,
    isPremium: role === "premium" || role === "admin",
    isAdmin: role === "admin",
  };
}

// Middleware that recomputes derived state on every set
const withComputed =
  (config: StateCreator<AuthStore>): StateCreator<AuthStore> =>
  (set, get, api) => {
    const computedSet: typeof set = (partial, replace) => {
      set((state) => {
        const next = typeof partial === "function" ? partial(state) : partial;
        const merged = { ...state, ...next };
        return { ...next, ...computeGetters(merged) } as AuthStore;
      }, replace as boolean & undefined);
    };
    return config(computedSet, get, api);
  };

export const useAuthStore = create<AuthStore>()(
  withComputed((set, get) => ({
    user: null,
    accessToken: null,
    isLoading: false,
    isInitializing: true,
    error: null,
    isAuthenticated: false,
    isPremium: false,
    isAdmin: false,

    login: async (email, password) => {
      set({ isLoading: true, error: null });
      try {
        const { data } = await apiClient.post<LoginResponse>(
          "/auth/login",
          { email, password },
        );
        set({ accessToken: data.access_token });
        const { data: user } = await apiClient.get<UserResponse>("/auth/me");
        set({ user, isLoading: false, isInitializing: false });
      } catch (err: unknown) {
        const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
        set({ isLoading: false, error: extractErrorMessage(detail) });
      }
    },

    register: async (email, password, consent, newsletterOptIn = false) => {
      set({ isLoading: true, error: null });
      try {
        await apiClient.post("/auth/register", {
          email,
          password,
          consent,
          newsletter_opt_in: newsletterOptIn,
        });
        set({ isLoading: false });
      } catch (err: unknown) {
        const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
        set({ isLoading: false, error: extractErrorMessage(detail) ?? "Registration failed" });
      }
    },

    fetchUser: async () => {
      try {
        const { data: user } = await apiClient.get<UserResponse>("/auth/me");
        set({ user });
      } catch (err: unknown) {
        const status = (err as { response?: { status?: number } })?.response?.status;
        if (status !== 401) {
          console.error("[auth] fetchUser failed:", err);
          const detail = (err as { response?: { data?: { detail?: unknown } } })
            ?.response?.data?.detail;
          set({ error: detail ? extractErrorMessage(detail) : "Failed to fetch user profile" });
        }
        get().clearAuth();
      }
    },

    logout: async () => {
      try {
        await apiClient.post("/auth/logout");
      } catch {
        // Clear local state even if server call fails
      }
      get().clearAuth();
    },

    checkSession: async () => {
      try {
        const { data } = await apiClient.post<LoginResponse>("/auth/refresh");
        set({ accessToken: data.access_token });
        const { data: user } = await apiClient.get<UserResponse>("/auth/me");
        set({ user, isInitializing: false });
      } catch (err: unknown) {
        const status = (err as { response?: { status?: number } })?.response?.status;
        if (status !== 401) {
          console.error("[auth] checkSession failed:", err);
          const detail = (err as { response?: { data?: { detail?: unknown } } })
            ?.response?.data?.detail;
          set({ isInitializing: false, error: detail ? extractErrorMessage(detail) : "Session check failed" });
        } else {
          set({ isInitializing: false });
        }
      }
    },

    clearAuth: () => {
      set({
        user: null,
        accessToken: null,
        isLoading: false,
        error: null,
      });
    },

    clearError: () => set({ error: null }),
  })),
);
