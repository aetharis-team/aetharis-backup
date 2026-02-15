import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

// Mock AladinViewer (lazy-loaded)
vi.mock("./AladinViewer", () => ({
  default: () => <div data-testid="aladin-viewer-mock" />,
}));

// Mock motion/react to avoid animation complexity in tests
vi.mock("motion/react", () => ({
  motion: {
    div: ({
      children,
      ...props
    }: {
      children?: React.ReactNode;
      [key: string]: unknown;
    }) => <div {...filterDomProps(props)}>{children}</div>,
  },
  AnimatePresence: ({ children }: { children?: React.ReactNode }) => <>{children}</>,
}));

function filterDomProps(props: Record<string, unknown>) {
  const filtered: Record<string, unknown> = {};
  for (const [key, val] of Object.entries(props)) {
    if (typeof val !== "function" && key !== "initial" && key !== "animate" && key !== "exit" && key !== "transition") {
      filtered[key] = val;
    }
  }
  return filtered;
}

import SkyViewPanel from "./SkyViewPanel";

function renderPanel(overrides: Partial<React.ComponentProps<typeof SkyViewPanel>> = {}) {
  const defaultProps: React.ComponentProps<typeof SkyViewPanel> = {
    ra: 83.8,
    dec: -5.4,
    sources: [],
    anomalyMap: null,
    selectedSourceId: null,
    onSourceClick: vi.fn(),
    ...overrides,
  };

  return render(
    <I18nextProvider i18n={testI18n}>
      <SkyViewPanel {...defaultProps} />
    </I18nextProvider>,
  );
}

describe("SkyViewPanel", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("renders the toggle button with Sky View title", () => {
    renderPanel();
    expect(screen.getByRole("button", { expanded: false })).toBeInTheDocument();
    expect(screen.getByText("Sky View")).toBeInTheDocument();
  });

  it("is collapsed by default", () => {
    renderPanel();
    expect(screen.queryByTestId("aladin-viewer-mock")).not.toBeInTheDocument();
  });

  it("expands when toggle is clicked", async () => {
    const user = userEvent.setup();
    renderPanel();

    const toggle = screen.getByText("Sky View");
    await user.click(toggle);

    expect(screen.getByText("DSS2")).toBeInTheDocument();
    expect(screen.getByText("2MASS")).toBeInTheDocument();
  });

  it("shows filter checkboxes when expanded", async () => {
    const user = userEvent.setup();
    renderPanel();

    await user.click(screen.getByText("Sky View"));

    expect(screen.getByText("Show all")).toBeInTheDocument();
    expect(screen.getByText("Anomalies only")).toBeInTheDocument();
  });

  it("shows status bar with RA/Dec when expanded", async () => {
    const user = userEvent.setup();
    renderPanel();

    await user.click(screen.getByText("Sky View"));

    expect(screen.getByText(/RA 83.800/)).toBeInTheDocument();
    expect(screen.getByText(/Dec -5.400/)).toBeInTheDocument();
  });

  it("renders resize handle when expanded", async () => {
    const user = userEvent.setup();
    renderPanel();

    await user.click(screen.getByText("Sky View"));

    expect(screen.getByRole("separator")).toBeInTheDocument();
  });

  it("persists open state to localStorage", async () => {
    const user = userEvent.setup();
    renderPanel();

    await user.click(screen.getByText("Sky View"));

    const stored = JSON.parse(localStorage.getItem("aetharis:skyview") ?? "{}");
    expect(stored.isOpen).toBe(true);
  });
});
