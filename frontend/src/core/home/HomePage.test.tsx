import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import HomePage from "./HomePage";

const mockNavigate = vi.fn();

vi.mock("react-router", async () => {
  const actual = await vi.importActual<typeof import("react-router")>("react-router");
  return { ...actual, useNavigate: () => mockNavigate };
});

const mockIsModuleLocked = vi.fn((name: string) => name === "launch_risk" || name === "globe_3d");

vi.mock("@/store/modules", () => ({
  useModuleStore: vi.fn((selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      definitions: [
        { name: "cosmic_queries", displayName: "Cosmic Queries", description: "Natural language queries for space data", tier: "free", icon: "Telescope", path: "/modules/cosmic-queries" },
        { name: "discovery_engine", displayName: "Discovery Engine", description: "AI-powered discovery of celestial patterns", tier: "free", icon: "Sparkles", path: "/modules/discovery-engine" },
        { name: "launch_risk", displayName: "Launch Risk", description: "Launch window risk assessment", tier: "premium", icon: "Rocket", path: "/modules/launch-risk" },
        { name: "globe_3d", displayName: "Globe 3D", description: "Interactive 3D globe visualization", tier: "premium", icon: "Globe", path: "/modules/globe-3d" },
      ],
      isModuleLocked: mockIsModuleLocked,
    }),
  ),
}));

function renderPage() {
  return render(
    <I18nextProvider i18n={testI18n}>
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    </I18nextProvider>,
  );
}

describe("HomePage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockIsModuleLocked.mockImplementation((name: string) => name === "launch_risk" || name === "globe_3d");
  });

  it("renders page title", () => {
    renderPage();
    expect(screen.getByText("Welcome to Aetharis")).toBeInTheDocument();
  });

  it("renders page subtitle", () => {
    renderPage();
    expect(screen.getByText("Explore space data with AI-powered modules")).toBeInTheDocument();
  });

  it("renders all module cards", () => {
    renderPage();
    expect(screen.getByText("Cosmic Queries")).toBeInTheDocument();
    expect(screen.getByText("Discovery Engine")).toBeInTheDocument();
    expect(screen.getByText("Launch Risk")).toBeInTheDocument();
    expect(screen.getByText("Globe 3D")).toBeInTheDocument();
  });

  it("renders module descriptions", () => {
    renderPage();
    expect(screen.getByText("Natural language queries for space data")).toBeInTheDocument();
    expect(screen.getByText("AI-powered discovery of celestial patterns")).toBeInTheDocument();
  });

  it("renders premium badge for premium modules", () => {
    renderPage();
    const premiumBadges = screen.getAllByText("Premium");
    expect(premiumBadges.length).toBe(2);
  });

  it("renders lock icon for locked modules", () => {
    renderPage();
    const lockIcons = screen.getAllByLabelText("Premium");
    expect(lockIcons.length).toBe(2);
  });

  it("navigates to module path on click for unlocked module", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByLabelText("Cosmic Queries"));
    expect(mockNavigate).toHaveBeenCalledWith("/modules/cosmic-queries");
  });

  it("does not navigate for locked modules", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByLabelText("Launch Risk"));
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  it("locked module buttons are disabled", () => {
    renderPage();
    const launchRiskBtn = screen.getByLabelText("Launch Risk");
    expect(launchRiskBtn).toBeDisabled();
  });

  it("unlocked module buttons are not disabled", () => {
    renderPage();
    const cosmicQueriesBtn = screen.getByLabelText("Cosmic Queries");
    expect(cosmicQueriesBtn).not.toBeDisabled();
  });
});
