import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import Shell from "./Shell";

vi.mock("./StatusIndicator", () => ({
  default: () => <div data-testid="status-indicator" />,
}));

vi.mock("@/store/auth", () => ({
  useAuthStore: vi.fn((selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      user: { email: "test@test.com" },
      logout: vi.fn().mockResolvedValue(undefined),
    }),
  ),
}));

const mockDefinitions = [
  { name: "cosmic_queries", displayName: "Cosmic Queries" },
  { name: "discovery_engine", displayName: "Discovery Engine" },
  { name: "launch_risk", displayName: "Launch Risk" },
  { name: "globe_3d", displayName: "Globe 3D" },
];

vi.mock("@/store/modules", () => ({
  useModuleStore: vi.fn((selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      definitions: mockDefinitions,
      enabledModules: ["cosmic_queries", "discovery_engine"],
      isModuleLocked: (name: string) => name === "launch_risk" || name === "globe_3d",
    }),
  ),
}));

function renderShell() {
  return render(
    <MemoryRouter>
      <Shell />
    </MemoryRouter>,
  );
}

describe("Shell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    // Mock matchMedia
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    });
  });

  it("renders shell container", () => {
    renderShell();
    expect(screen.getByTestId("shell")).toBeInTheDocument();
  });

  it("renders sidebar", () => {
    renderShell();
    expect(screen.getByTestId("sidebar")).toBeInTheDocument();
  });

  it("renders TopBar with Aetharis title", () => {
    renderShell();
    expect(screen.getByText("Aetharis")).toBeInTheDocument();
  });

  it("renders module buttons in sidebar", () => {
    renderShell();
    // Home button + all 4 modules rendered (2 free + 2 premium locked)
    const sidebar = screen.getByTestId("sidebar");
    const nav = sidebar.querySelector("nav");
    expect(nav).toBeInTheDocument();
    expect(nav!.querySelectorAll("button").length).toBe(5);
  });

  it("has flex h-screen layout", () => {
    renderShell();
    const shell = screen.getByTestId("shell");
    expect(shell.className).toContain("flex");
    expect(shell.className).toContain("h-screen");
  });

  it("renders main content area", () => {
    renderShell();
    expect(screen.getByRole("main")).toBeInTheDocument();
  });
});
