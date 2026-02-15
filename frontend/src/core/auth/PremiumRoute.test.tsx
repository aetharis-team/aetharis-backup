import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import PremiumRoute from "./PremiumRoute";
import { useAuthStore } from "@/store/auth";

vi.mock("@/store/auth", () => ({
  useAuthStore: vi.fn(),
}));

function mockAuth(overrides: Record<string, unknown> = {}) {
  const state = { isPremium: false, isAdmin: false, ...overrides };
  vi.mocked(useAuthStore).mockImplementation(
    (selector: unknown) => (selector as (s: typeof state) => unknown)(state),
  );
}

describe("PremiumRoute", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders children when user is premium", () => {
    mockAuth({ isPremium: true });
    render(
      <PremiumRoute>
        <div data-testid="protected">Content</div>
      </PremiumRoute>,
    );
    expect(screen.getByTestId("protected")).toBeInTheDocument();
  });

  it("renders children when user is admin (isPremium=true for admin)", () => {
    mockAuth({ isPremium: true, isAdmin: true });
    render(
      <PremiumRoute>
        <div data-testid="protected">Content</div>
      </PremiumRoute>,
    );
    expect(screen.getByTestId("protected")).toBeInTheDocument();
  });

  it("blocks free user and shows locked page", () => {
    mockAuth({ isPremium: false });
    render(
      <PremiumRoute>
        <div data-testid="protected">Content</div>
      </PremiumRoute>,
    );
    expect(screen.queryByTestId("protected")).not.toBeInTheDocument();
    expect(screen.getByTestId("locked-module-page")).toBeInTheDocument();
  });

  it("passes moduleName to LockedModulePage", () => {
    mockAuth({ isPremium: false });
    render(
      <PremiumRoute moduleName="Launch Risk">
        <div>Content</div>
      </PremiumRoute>,
    );
    expect(screen.getByText(/Launch Risk/)).toBeInTheDocument();
  });
});
