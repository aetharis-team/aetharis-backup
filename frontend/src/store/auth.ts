import type { TokenResponse, UserResponse } from "@/shared/types/api";

export interface AuthState {
  user: UserResponse | null;
  tokens: TokenResponse | null;
  isLoading: boolean;
  error: string | null;
}

export interface AuthActions {
  setTokens: (tokens: TokenResponse) => void;
  clearAuth: () => void;
}

// Stub -- will be replaced in 5a.3 with full Zustand store
export const useAuthStore = {
  getState: (): AuthState & AuthActions => ({
    user: null,
    tokens: null,
    isLoading: false,
    error: null,
    setTokens: () => {},
    clearAuth: () => {},
  }),
};
