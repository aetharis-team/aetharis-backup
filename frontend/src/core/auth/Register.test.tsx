import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import Register from "./Register";
import { useAuthStore } from "@/store/auth";

const mockRegister = vi.fn();
const mockClearError = vi.fn();
const mockNavigate = vi.fn();

vi.mock("@/store/auth", () => ({
  useAuthStore: Object.assign(vi.fn(), { getState: vi.fn() }),
}));

vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return { ...actual, useNavigate: () => mockNavigate };
});

const defaultState = {
  register: mockRegister,
  clearError: mockClearError,
  isLoading: false,
  error: null,
};

function mockAuthStore(overrides: Record<string, unknown> = {}) {
  const state = { ...defaultState, ...overrides };
  vi.mocked(useAuthStore).mockImplementation(
    (selector: unknown) => (selector as (s: typeof state) => unknown)(state),
  );
  vi.mocked(useAuthStore.getState).mockReturnValue(state as unknown as ReturnType<typeof useAuthStore.getState>);
}

function renderRegister() {
  return render(
    <I18nextProvider i18n={testI18n}>
      <MemoryRouter>
        <Register />
      </MemoryRouter>
    </I18nextProvider>,
  );
}

describe("Register", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockRegister.mockResolvedValue(undefined);
    mockAuthStore();
  });

  it("renders email, password, and confirm password fields", () => {
    renderRegister();
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password$/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/confirm password/i)).toBeInTheDocument();
  });

  it("renders consent checkbox unchecked by default", () => {
    renderRegister();
    const checkbox = screen.getByTestId("consent-checkbox");
    expect(checkbox).not.toBeChecked();
  });

  it("shows error for password less than 8 characters", async () => {
    const user = userEvent.setup();
    renderRegister();
    await user.type(screen.getByLabelText(/email/i), "test@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "short");
    await user.type(screen.getByLabelText(/confirm password/i), "short");
    await user.click(screen.getByTestId("consent-checkbox"));
    await user.click(screen.getByRole("button", { name: /create account/i }));
    expect(await screen.findByText(/at least 8 characters/i)).toBeInTheDocument();
  });

  it("shows error when passwords do not match", async () => {
    const user = userEvent.setup();
    renderRegister();
    await user.type(screen.getByLabelText(/email/i), "test@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "password123");
    await user.type(screen.getByLabelText(/confirm password/i), "different123");
    await user.click(screen.getByTestId("consent-checkbox"));
    await user.click(screen.getByRole("button", { name: /create account/i }));
    expect(await screen.findByText(/passwords do not match/i)).toBeInTheDocument();
  });

  it("blocks submission without consent", async () => {
    const user = userEvent.setup();
    renderRegister();
    await user.type(screen.getByLabelText(/email/i), "test@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "password123");
    await user.type(screen.getByLabelText(/confirm password/i), "password123");
    // Do NOT click consent
    await user.click(screen.getByRole("button", { name: /create account/i }));
    expect(await screen.findByText(/must accept the privacy policy/i)).toBeInTheDocument();
    expect(mockRegister).not.toHaveBeenCalled();
  });

  it("calls authStore.register on valid submit with consent", async () => {
    const user = userEvent.setup();
    renderRegister();
    await user.type(screen.getByLabelText(/email/i), "test@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "password123");
    await user.type(screen.getByLabelText(/confirm password/i), "password123");
    await user.click(screen.getByTestId("consent-checkbox"));
    await user.click(screen.getByRole("button", { name: /create account/i }));
    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith("test@example.com", "password123", true, false);
    });
  });

  it("displays API error (e.g., 409 email taken)", () => {
    mockAuthStore({ error: "Email already registered" });
    renderRegister();
    expect(screen.getByText("Email already registered")).toBeInTheDocument();
  });

  it("has a link to login page", () => {
    renderRegister();
    expect(screen.getByRole("link", { name: /sign in/i })).toHaveAttribute("href", "/login");
  });

  it("has a link to privacy policy", () => {
    renderRegister();
    expect(screen.getByRole("link", { name: /privacy policy/i })).toHaveAttribute("href", "/privacy");
  });

  it("clears error on mount", () => {
    mockAuthStore({ error: "previous error" });
    renderRegister();
    expect(mockClearError).toHaveBeenCalled();
  });

  it("navigates to /login on successful register", async () => {
    const user = userEvent.setup();
    renderRegister();
    await user.type(screen.getByLabelText(/email/i), "test@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "password123");
    await user.type(screen.getByLabelText(/confirm password/i), "password123");
    await user.click(screen.getByTestId("consent-checkbox"));
    await user.click(screen.getByRole("button", { name: /create account/i }));
    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith("/login");
    });
  });
});
