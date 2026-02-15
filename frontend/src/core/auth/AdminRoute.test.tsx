import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AdminRoute from "./AdminRoute";
import { useAuthStore } from "@/store/auth";

vi.mock("@/store/auth", () => ({
  useAuthStore: vi.fn(),
}));

function mockAuth(overrides: Record<string, unknown> = {}) {
  const state = { isAdmin: false, isPremium: false, ...overrides };
  vi.mocked(useAuthStore).mockImplementation(
    (selector: unknown) => (selector as (s: typeof state) => unknown)(state),
  );
}

function renderAdminRoute() {
  return render(
    <MemoryRouter>
      <AdminRoute>
        <div data-testid="admin-content">Admin Content</div>
      </AdminRoute>
    </MemoryRouter>,
  );
}

describe("AdminRoute", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders children when user is admin", () => {
    mockAuth({ isAdmin: true });
    renderAdminRoute();
    expect(screen.getByTestId("admin-content")).toBeInTheDocument();
  });

  it("redirects non-admin to /", () => {
    mockAuth({ isAdmin: false });
    renderAdminRoute();
    expect(screen.queryByTestId("admin-content")).not.toBeInTheDocument();
  });

  it("redirects premium user (non-admin) to /", () => {
    mockAuth({ isAdmin: false, isPremium: true });
    renderAdminRoute();
    expect(screen.queryByTestId("admin-content")).not.toBeInTheDocument();
  });

  it("renders children when admin is also premium", () => {
    mockAuth({ isAdmin: true, isPremium: true });
    renderAdminRoute();
    expect(screen.getByTestId("admin-content")).toBeInTheDocument();
  });
});
