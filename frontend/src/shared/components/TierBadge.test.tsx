import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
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

function renderBadge() {
  return render(
    <I18nextProvider i18n={testI18n}>
      <TierBadge />
    </I18nextProvider>,
  );
}

describe("TierBadge", () => {
  beforeEach(() => vi.clearAllMocks());

  it('renders "Free" for user role', () => {
    mockAuth({ user: { role: "user" } });
    renderBadge();
    expect(screen.getByText("Free")).toBeInTheDocument();
  });

  it('renders "Premium" for premium role', () => {
    mockAuth({ user: { role: "premium" }, isPremium: true });
    renderBadge();
    expect(screen.getByText("Premium")).toBeInTheDocument();
  });

  it('renders "Admin" for admin role', () => {
    mockAuth({ user: { role: "admin" }, isPremium: true, isAdmin: true });
    renderBadge();
    expect(screen.getByText("Admin")).toBeInTheDocument();
  });

  it("applies slate style for free tier", () => {
    mockAuth({ user: { role: "user" } });
    renderBadge();
    const badge = screen.getByTestId("tier-badge");
    expect(badge.className).toContain("bg-slate");
  });

  it("applies stellar style for premium tier", () => {
    mockAuth({ user: { role: "premium" }, isPremium: true });
    renderBadge();
    const badge = screen.getByTestId("tier-badge");
    expect(badge.className).toContain("stellar");
  });

  it("applies flare style for admin tier", () => {
    mockAuth({ user: { role: "admin" }, isPremium: true, isAdmin: true });
    renderBadge();
    const badge = screen.getByTestId("tier-badge");
    expect(badge.className).toContain("flare");
  });

  it("renders nothing when no user", () => {
    mockAuth({ user: null });
    const { container } = renderBadge();
    expect(container.firstChild).toBeNull();
  });

  it("has data-testid for integration", () => {
    mockAuth({ user: { role: "user" } });
    renderBadge();
    expect(screen.getByTestId("tier-badge")).toBeInTheDocument();
  });
});
