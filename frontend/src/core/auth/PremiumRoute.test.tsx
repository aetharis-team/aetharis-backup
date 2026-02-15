import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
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

function renderPremiumRoute(props: { moduleName?: string; children: React.ReactNode }) {
  return render(
    <I18nextProvider i18n={testI18n}>
      <PremiumRoute moduleName={props.moduleName}>{props.children}</PremiumRoute>
    </I18nextProvider>,
  );
}

describe("PremiumRoute", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders children when user is premium", () => {
    mockAuth({ isPremium: true });
    renderPremiumRoute({ children: <div data-testid="protected">Content</div> });
    expect(screen.getByTestId("protected")).toBeInTheDocument();
  });

  it("renders children when user is admin (isPremium=true for admin)", () => {
    mockAuth({ isPremium: true, isAdmin: true });
    renderPremiumRoute({ children: <div data-testid="protected">Content</div> });
    expect(screen.getByTestId("protected")).toBeInTheDocument();
  });

  it("blocks free user and shows locked page", () => {
    mockAuth({ isPremium: false });
    renderPremiumRoute({ children: <div data-testid="protected">Content</div> });
    expect(screen.queryByTestId("protected")).not.toBeInTheDocument();
    expect(screen.getByTestId("locked-module-page")).toBeInTheDocument();
  });

  it("passes moduleName to LockedModulePage", () => {
    mockAuth({ isPremium: false });
    renderPremiumRoute({ moduleName: "Launch Risk", children: <div>Content</div> });
    expect(screen.getByText(/Launch Risk/)).toBeInTheDocument();
  });
});
