import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import TopBar from "./TopBar";
import { useAuthStore } from "@/store/auth";

vi.mock("@/store/auth", () => ({
  useAuthStore: vi.fn(),
}));

vi.mock("./StatusIndicator", () => ({
  default: () => <div data-testid="status-indicator" />,
}));

function mockAuth(overrides: Record<string, unknown> = {}) {
  const state = {
    user: { email: "test@example.com", role: "user" },
    isPremium: false,
    isAdmin: false,
    ...overrides,
  };
  vi.mocked(useAuthStore).mockImplementation(
    (selector: unknown) => (selector as (s: typeof state) => unknown)(state),
  );
}

function renderTopBar() {
  return render(
    <I18nextProvider i18n={testI18n}>
      <TopBar />
    </I18nextProvider>,
  );
}

describe("TopBar", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders Aetharis title", () => {
    mockAuth();
    renderTopBar();
    expect(screen.getByText("Aetharis")).toBeInTheDocument();
  });

  it("renders user email", () => {
    mockAuth();
    renderTopBar();
    expect(screen.getByText("test@example.com")).toBeInTheDocument();
  });

  it("renders tier badge", () => {
    mockAuth();
    renderTopBar();
    expect(screen.getByTestId("tier-badge")).toBeInTheDocument();
  });

  it('shows "Free" badge for user role', () => {
    mockAuth({ user: { email: "free@test.com", role: "user" } });
    renderTopBar();
    expect(screen.getByText("Free")).toBeInTheDocument();
  });

  it('shows "Premium" badge for premium role', () => {
    mockAuth({ user: { email: "pro@test.com", role: "premium" }, isPremium: true });
    renderTopBar();
    expect(screen.getByText("Premium")).toBeInTheDocument();
  });

  it('shows "Admin" badge for admin role', () => {
    mockAuth({ user: { email: "admin@test.com", role: "admin" }, isPremium: true, isAdmin: true });
    renderTopBar();
    expect(screen.getByText("Admin")).toBeInTheDocument();
  });

  it("renders language selector", () => {
    mockAuth();
    renderTopBar();
    expect(screen.getByTestId("language-selector")).toBeInTheDocument();
  });
});
