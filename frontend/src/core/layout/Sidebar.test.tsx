import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import Sidebar from "./Sidebar";

const mockLogout = vi.fn().mockResolvedValue(undefined);
let mockIsAdmin = false;

vi.mock("@/store/auth", () => ({
  useAuthStore: vi.fn((selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      user: { email: "test@test.com" },
      logout: mockLogout,
      isAdmin: mockIsAdmin,
    }),
  ),
}));

const mockModules = [
  { name: "cosmic_queries", displayName: "Cosmic Queries", locked: false, enabled: true },
  { name: "discovery_engine", displayName: "Discovery Engine", locked: false, enabled: true },
  { name: "launch_risk", displayName: "Launch Risk", locked: true, enabled: false },
  { name: "globe_3d", displayName: "Globe 3D", locked: true, enabled: false },
];

function renderSidebar(collapsed = true, onToggle = vi.fn()) {
  return {
    onToggle,
    ...render(
      <I18nextProvider i18n={testI18n}>
        <MemoryRouter>
          <Sidebar collapsed={collapsed} onToggle={onToggle} modules={mockModules} />
        </MemoryRouter>
      </I18nextProvider>,
    ),
  };
}

describe("Sidebar", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockIsAdmin = false;
  });

  it("renders sidebar element", () => {
    renderSidebar();
    expect(screen.getByTestId("sidebar")).toBeInTheDocument();
  });

  it("shows expand button when collapsed", () => {
    renderSidebar(true);
    expect(screen.getByLabelText("Expand sidebar")).toBeInTheDocument();
  });

  it("shows collapse button when expanded", () => {
    renderSidebar(false);
    expect(screen.getByLabelText("Collapse sidebar")).toBeInTheDocument();
  });

  it("calls onToggle when toggle button is clicked", async () => {
    const user = userEvent.setup();
    const { onToggle } = renderSidebar(true);
    await user.click(screen.getByLabelText("Expand sidebar"));
    expect(onToggle).toHaveBeenCalledTimes(1);
  });

  it("toggles via [ key", () => {
    const onToggle = vi.fn();
    renderSidebar(true, onToggle);
    fireEvent.keyDown(window, { key: "[" });
    expect(onToggle).toHaveBeenCalledTimes(1);
  });

  it("shows module names when expanded", () => {
    renderSidebar(false);
    expect(screen.getByText("Cosmic Queries")).toBeInTheDocument();
    expect(screen.getByText("Discovery Engine")).toBeInTheDocument();
    expect(screen.getByText("Launch Risk")).toBeInTheDocument();
    expect(screen.getByText("Globe 3D")).toBeInTheDocument();
  });

  it("shows lock icon for premium modules", () => {
    renderSidebar(false);
    const lockIcons = screen.getAllByLabelText("Premium");
    expect(lockIcons.length).toBe(2);
  });

  it("shows LED pulse for active enabled modules", () => {
    renderSidebar(false);
    const activeLeds = screen.getAllByLabelText("Active");
    expect(activeLeds.length).toBe(2);
  });

  it("shows logout button", () => {
    renderSidebar(false);
    expect(screen.getByLabelText("Logout")).toBeInTheDocument();
  });

  it("calls logout on logout click", async () => {
    const user = userEvent.setup();
    renderSidebar(false);
    await user.click(screen.getByLabelText("Logout"));
    expect(mockLogout).toHaveBeenCalledTimes(1);
  });

  it("shows admin link when user is admin", () => {
    mockIsAdmin = true;
    renderSidebar(false);
    expect(screen.getByText("Admin")).toBeInTheDocument();
  });

  it("hides admin link for non-admin users", () => {
    mockIsAdmin = false;
    renderSidebar(false);
    expect(screen.queryByText("Admin")).not.toBeInTheDocument();
  });

  describe("regression_ISSUE125_api_docs_link", () => {
    afterEach(() => {
      vi.unstubAllEnvs();
    });

    it("renders API Docs link in dev mode", () => {
      vi.stubEnv("DEV", true);
      renderSidebar(false);
      expect(screen.getByLabelText("API Docs")).toBeInTheDocument();
    });

    it("API Docs link has target=_blank in dev mode", () => {
      vi.stubEnv("DEV", true);
      renderSidebar(false);
      const link = screen.getByLabelText("API Docs");
      expect(link).toHaveAttribute("target", "_blank");
    });

    it("does not render API Docs link in prod mode", () => {
      vi.stubEnv("DEV", false);
      renderSidebar(false);
      expect(screen.queryByLabelText("API Docs")).not.toBeInTheDocument();
    });
  });

  describe("regression_ISSUE124_home_nav_item", () => {
    it("renders Home nav item in sidebar", () => {
      renderSidebar(false);
      expect(screen.getByLabelText("Home")).toBeInTheDocument();
    });
  });
});
