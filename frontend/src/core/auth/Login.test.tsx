import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import Login from "./Login";
import { useAuthStore } from "@/store/auth";

const mockLogin = vi.fn();
const mockClearError = vi.fn();
const mockCheckSession = vi.fn();
const mockNavigate = vi.fn();

vi.mock("@/store/auth", () => ({
  useAuthStore: vi.fn(),
}));

vi.mock("react-router", async () => {
  const actual = await vi.importActual("react-router");
  return { ...actual, useNavigate: () => mockNavigate };
});

const defaultState = {
  login: mockLogin,
  clearError: mockClearError,
  checkSession: mockCheckSession,
  isLoading: false,
  isInitializing: false,
  error: null,
  isAuthenticated: false,
};

function mockAuthStore(overrides: Record<string, unknown> = {}) {
  const state = { ...defaultState, ...overrides };
  vi.mocked(useAuthStore).mockImplementation(
    (selector: unknown) => (selector as (s: typeof state) => unknown)(state),
  );
}

function renderLogin() {
  return render(
    <I18nextProvider i18n={testI18n}>
      <MemoryRouter>
        <Login />
      </MemoryRouter>
    </I18nextProvider>,
  );
}

describe("Login", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockLogin.mockResolvedValue(undefined);
    mockAuthStore();
  });

  it("renders email and password fields", () => {
    renderLogin();
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password$/i)).toBeInTheDocument();
  });

  it("renders submit button", () => {
    renderLogin();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("shows validation error for invalid email", async () => {
    const user = userEvent.setup();
    renderLogin();
    await user.type(screen.getByLabelText(/email/i), "notanemail");
    await user.type(screen.getByLabelText(/^password$/i), "password123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText(/invalid email/i)).toBeInTheDocument();
  });

  it("shows validation error for empty password", async () => {
    const user = userEvent.setup();
    renderLogin();
    await user.type(screen.getByLabelText(/email/i), "test@example.com");
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText(/password is required/i)).toBeInTheDocument();
  });

  it("calls authStore.login on valid submit", async () => {
    const user = userEvent.setup();
    renderLogin();
    await user.type(screen.getByLabelText(/email/i), "test@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "password123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith("test@example.com", "password123");
    });
  });

  it("displays API error from store", () => {
    mockAuthStore({ error: "Invalid credentials" });
    renderLogin();
    expect(screen.getByText("Invalid credentials")).toBeInTheDocument();
  });

  it("has a link to register page", () => {
    renderLogin();
    expect(screen.getByRole("link", { name: /create an account/i })).toHaveAttribute(
      "href",
      "/register",
    );
  });

  it("redirects to / when authenticated", () => {
    mockAuthStore({ isAuthenticated: true });
    renderLogin();
    expect(mockNavigate).toHaveBeenCalledWith("/", { replace: true });
  });

  it("clears error on mount", () => {
    mockAuthStore({ error: "previous error" });
    renderLogin();
    expect(mockClearError).toHaveBeenCalled();
  });

  it("calls checkSession when initializing", () => {
    mockAuthStore({ isInitializing: true });
    renderLogin();
    expect(mockCheckSession).toHaveBeenCalled();
  });

  it("renders nothing while initializing", () => {
    mockAuthStore({ isInitializing: true });
    const { container } = renderLogin();
    expect(container.querySelector("form")).toBeNull();
  });

  it("displays inactive user message", () => {
    mockAuthStore({ error: "Inactive user" });
    renderLogin();
    expect(screen.getByText("Account is inactive")).toBeInTheDocument();
  });
});
