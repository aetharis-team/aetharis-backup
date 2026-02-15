import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import TopBar from "./TopBar";
import { useAuthStore } from "@/store/auth";

vi.mock("@/store/auth", () => ({
  useAuthStore: vi.fn(),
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

describe("TopBar", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders Aetharis title", () => {
    mockAuth();
    render(<TopBar />);
    expect(screen.getByText("Aetharis")).toBeInTheDocument();
  });

  it("renders user email", () => {
    mockAuth();
    render(<TopBar />);
    expect(screen.getByText("test@example.com")).toBeInTheDocument();
  });

  it("renders tier badge", () => {
    mockAuth();
    render(<TopBar />);
    expect(screen.getByTestId("tier-badge")).toBeInTheDocument();
  });

  it('shows "Free" badge for user role', () => {
    mockAuth({ user: { email: "free@test.com", role: "user" } });
    render(<TopBar />);
    expect(screen.getByText("Free")).toBeInTheDocument();
  });

  it('shows "Premium" badge for premium role', () => {
    mockAuth({ user: { email: "pro@test.com", role: "premium" }, isPremium: true });
    render(<TopBar />);
    expect(screen.getByText("Premium")).toBeInTheDocument();
  });

  it('shows "Admin" badge for admin role', () => {
    mockAuth({ user: { email: "admin@test.com", role: "admin" }, isPremium: true, isAdmin: true });
    render(<TopBar />);
    expect(screen.getByText("Admin")).toBeInTheDocument();
  });
});
