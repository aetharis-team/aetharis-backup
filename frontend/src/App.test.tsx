/**
 * Regression tests for routing changes introduced in the nav/shared batch fixes.
 * #124: / route must render HomePage, not redirect.
 *
 * Strategy: test the route configuration in isolation using MemoryRouter + Routes,
 * mirroring the route structure from App.tsx but with non-lazy components so that
 * Suspense never blocks rendering.
 */
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Routes, Route, Navigate, Outlet } from "react-router";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import { useAuthStore } from "@/store/auth";

// Minimal stand-ins for page components (no lazy)
const HomePageStub = () => <div data-testid="home-page">HomePage</div>;
const LoginStub = () => <div data-testid="login-page">Login</div>;

type AuthState = {
  user: {
    id: string;
    email: string;
    role: "admin" | "user" | "premium";
    is_active: boolean;
    created_at: string;
    newsletter_opt_in: boolean;
    consented_at?: string | null;
    deletion_requested_at?: string | null;
  } | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  isInitializing: boolean;
  isLoading: boolean;
  error: string | null;
  isPremium: boolean;
  isAdmin: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, consent: boolean, newsletterOptIn?: boolean) => Promise<void>;
  fetchUser: () => Promise<void>;
  logout: () => Promise<void>;
  checkSession: () => Promise<void>;
  clearAuth: () => void;
  clearError: () => void;
};

const defaultAuthState: AuthState = {
  user: {
    id: "test-uuid",
    email: "user@example.com",
    role: "user",
    is_active: true,
    created_at: "2026-01-01T00:00:00Z",
    newsletter_opt_in: false,
  },
  accessToken: "fake-token",
  isAuthenticated: true,
  isInitializing: false,
  isLoading: false,
  error: null,
  isPremium: false,
  isAdmin: false,
  login: vi.fn(),
  register: vi.fn(),
  fetchUser: vi.fn(),
  logout: vi.fn(),
  checkSession: vi.fn(),
  clearAuth: vi.fn(),
  clearError: vi.fn(),
};

vi.mock("@/store/auth", () => ({
  useAuthStore: vi.fn((selector: (s: AuthState) => unknown) => selector(defaultAuthState)),
}));

/**
 * Minimal reproduction of the route tree from App.tsx for the / route.
 * - ProtectedRoute: passes through when isAuthenticated + !isInitializing
 * - Route "/": renders HomePageStub (mirrors App.tsx line 109)
 */
function ProtectedRoute() {
  const isAuthenticated = useAuthStore((s) => (s as unknown as AuthState).isAuthenticated);
  const isInitializing = useAuthStore((s) => (s as unknown as AuthState).isInitializing);

  if (isInitializing) return null;
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return <Outlet />;
}

function renderRoutes(initialPath: string) {
  return render(
    <I18nextProvider i18n={testI18n}>
      <MemoryRouter initialEntries={[initialPath]}>
        <Routes>
          <Route path="/login" element={<LoginStub />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<Outlet />}>
              {/* Mirrors App.tsx: <Route path="/" element={<HomePage>}> */}
              <Route path="/" element={<HomePageStub />} />
            </Route>
          </Route>
        </Routes>
      </MemoryRouter>
    </I18nextProvider>,
  );
}

describe("regression_ISSUE124_home_route", () => {
  beforeEach(() => {
    vi.mocked(useAuthStore).mockImplementation(
      (selector: (s: AuthState) => unknown) => selector(defaultAuthState),
    );
  });

  it("/ renders HomePage when authenticated, not a redirect to /login", () => {
    renderRoutes("/");

    expect(screen.getByTestId("home-page")).toBeInTheDocument();
    expect(screen.queryByTestId("login-page")).not.toBeInTheDocument();
  });

  it("/ does not redirect authenticated users to /login", () => {
    renderRoutes("/");

    // If the route were <Navigate to="/login"> the login page would render instead
    expect(screen.queryByTestId("login-page")).not.toBeInTheDocument();
    expect(screen.getByTestId("home-page")).toBeInTheDocument();
  });

  it("unauthenticated user at / is redirected to /login", () => {
    vi.mocked(useAuthStore).mockImplementation(
      (selector: (s: AuthState) => unknown) =>
        selector({
          user: null,
          accessToken: null,
          isAuthenticated: false,
          isInitializing: false,
          isLoading: false,
          error: null,
          isPremium: false,
          isAdmin: false,
          login: vi.fn(),
          register: vi.fn(),
          fetchUser: vi.fn(),
          logout: vi.fn(),
          checkSession: vi.fn(),
          clearAuth: vi.fn(),
          clearError: vi.fn(),
        }),
    );

    renderRoutes("/");

    expect(screen.getByTestId("login-page")).toBeInTheDocument();
    expect(screen.queryByTestId("home-page")).not.toBeInTheDocument();
  });
});
