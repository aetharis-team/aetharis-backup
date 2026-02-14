import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Shell from "./Shell";

vi.mock("@/store/auth", () => ({
  useAuthStore: vi.fn((selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      user: { email: "test@test.com" },
      clearAuth: vi.fn(),
    }),
  ),
}));

const mockModules = [
  { name: "cosmic_queries", displayName: "Cosmic Queries", locked: false, enabled: true },
  { name: "discovery_engine", displayName: "Discovery Engine", locked: false, enabled: true },
];

function renderShell() {
  return render(
    <MemoryRouter>
      <Shell modules={mockModules} />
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
    // Sidebar is collapsed by default, so module icons are shown (2 modules, 2 buttons)
    const sidebar = screen.getByTestId("sidebar");
    const nav = sidebar.querySelector("nav");
    expect(nav).toBeInTheDocument();
    expect(nav!.querySelectorAll("button").length).toBe(2);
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
