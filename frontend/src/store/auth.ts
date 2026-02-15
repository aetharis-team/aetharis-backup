import { create, type StateCreator } from "zustand";
import { persist } from "zustand/middleware";
import type { TokenResponse, UserResponse } from "@/shared/types/api";
import { apiClient } from "@/api/client";

interface AuthState {
  user: UserResponse | null;
  tokens: TokenResponse | null;
  isLoading: boolean;
  error: string | null;
  isAuthenticated: boolean;
  isPremium: boolean;
  isAdmin: boolean;
}

interface AuthActions {
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, consent?: boolean, newsletterOptIn?: boolean) => Promise<void>;
  fetchUser: () => Promise<void>;
  setTokens: (tokens: TokenResponse) => void;
  clearAuth: () => void;
  clearError: () => void;
}

type AuthStore = AuthState & AuthActions;

function computeGetters(state: Pick<AuthState, "user" | "tokens">) {
  const hasAuth = !!(state.tokens?.access_token && state.user);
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
  persist(
    withComputed((set, get) => ({
      user: null,
      tokens: null,
      isLoading: false,
      error: null,
      isAuthenticated: false,
      isPremium: false,
      isAdmin: false,

      login: async (email, password) => {
        set({ isLoading: true, error: null });
        try {
          const { data: tokens } = await apiClient.post<TokenResponse>(
            "/auth/login",
            { email, password },
          );
          set({ tokens });
          const { data: user } = await apiClient.get<UserResponse>("/auth/me");
          set({ user, isLoading: false });
        } catch (err: unknown) {
          const message =
            (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
            "Login failed";
          set({ isLoading: false, error: message });
        }
      },

      register: async (email, password, consent = true, newsletterOptIn = false) => {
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
          const message =
            (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
            "Registration failed";
          set({ isLoading: false, error: message });
        }
      },

      fetchUser: async () => {
        try {
          const { data: user } = await apiClient.get<UserResponse>("/auth/me");
          set({ user });
          void get;
        } catch {
          get().clearAuth();
        }
      },

      setTokens: (tokens) => {
        set({ tokens });
      },

      clearAuth: () => {
        set({
          user: null,
          tokens: null,
          isLoading: false,
          error: null,
        });
      },

      clearError: () => set({ error: null }),
    })),
    {
      name: "aetharis-auth",
      partialize: (state) => ({ tokens: state.tokens }),
    },
  ),
);
