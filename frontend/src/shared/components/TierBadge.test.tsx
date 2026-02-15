import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import TierBadge from "./TierBadge";
import { useAuthStore } from "@/store/auth";

vi.mock("@/store/auth", () => ({
  useAuthStore: vi.fn(),
}));

function mockAuth(overrides: Record<string, unknown> = {}) {
  const state = {
    user: { role: "user" },
    isPremium: false,
    isAdmin: false,
    ...overrides,
  };
  vi.mocked(useAuthStore).mockImplementation(
    (selector: unknown) => (selector as (s: typeof state) => unknown)(state),
  );
}

describe("TierBadge", () => {
  beforeEach(() => vi.clearAllMocks());

  it('renders "Free" for user role', () => {
    mockAuth({ user: { role: "user" } });
    render(<TierBadge />);
    expect(screen.getByText("Free")).toBeInTheDocument();
  });

  it('renders "Premium" for premium role', () => {
    mockAuth({ user: { role: "premium" }, isPremium: true });
    render(<TierBadge />);
    expect(screen.getByText("Premium")).toBeInTheDocument();
  });

  it('renders "Admin" for admin role', () => {
    mockAuth({ user: { role: "admin" }, isPremium: true, isAdmin: true });
    render(<TierBadge />);
    expect(screen.getByText("Admin")).toBeInTheDocument();
  });

  it("applies slate style for free tier", () => {
    mockAuth({ user: { role: "user" } });
    render(<TierBadge />);
    const badge = screen.getByTestId("tier-badge");
    expect(badge.className).toContain("bg-slate");
  });

  it("applies stellar style for premium tier", () => {
    mockAuth({ user: { role: "premium" }, isPremium: true });
    render(<TierBadge />);
    const badge = screen.getByTestId("tier-badge");
    expect(badge.className).toContain("stellar");
  });

  it("applies flare style for admin tier", () => {
    mockAuth({ user: { role: "admin" }, isPremium: true, isAdmin: true });
    render(<TierBadge />);
    const badge = screen.getByTestId("tier-badge");
    expect(badge.className).toContain("flare");
  });

  it("renders nothing when no user", () => {
    mockAuth({ user: null });
    const { container } = render(<TierBadge />);
    expect(container.firstChild).toBeNull();
  });

  it("has data-testid for integration", () => {
    mockAuth({ user: { role: "user" } });
    render(<TierBadge />);
    expect(screen.getByTestId("tier-badge")).toBeInTheDocument();
  });
});
