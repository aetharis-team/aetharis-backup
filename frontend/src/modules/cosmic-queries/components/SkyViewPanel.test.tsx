import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

// Enriched mock: captures props passed to AladinViewer
let capturedAladinProps: Record<string, unknown> = {};
vi.mock("./AladinViewer", () => ({
  default: (props: Record<string, unknown>) => {
    capturedAladinProps = props;
    return <div data-testid="aladin-viewer-mock" />;
  },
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
    capturedAladinProps = {};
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

  describe("loadStoredState: restoring from localStorage", () => {
    it("restores isOpen:true and height", async () => {
      localStorage.setItem("aetharis:skyview", JSON.stringify({ isOpen: true, height: 400 }));
      renderPanel();

      // Panel should be open on mount
      await waitFor(() => {
        expect(screen.getByTestId("aladin-viewer-mock")).toBeInTheDocument();
      });
    });

    it("clamps height below MIN_HEIGHT (200)", () => {
      localStorage.setItem("aetharis:skyview", JSON.stringify({ isOpen: true, height: 50 }));
      renderPanel();

      // The panel is rendered -- height is clamped to 200, verified via style
      const panelContainer = screen.getByRole("separator").parentElement;
      const styledDiv = panelContainer?.querySelector("[style]");
      expect(styledDiv).toHaveStyle({ height: "200px" });
    });

    it("clamps height above MAX_HEIGHT (600)", () => {
      localStorage.setItem("aetharis:skyview", JSON.stringify({ isOpen: true, height: 999 }));
      renderPanel();

      const panelContainer = screen.getByRole("separator").parentElement;
      const styledDiv = panelContainer?.querySelector("[style]");
      expect(styledDiv).toHaveStyle({ height: "600px" });
    });

    it("defaults height when stored value is not a number", () => {
      localStorage.setItem("aetharis:skyview", JSON.stringify({ isOpen: true, height: "bad" }));
      renderPanel();

      const panelContainer = screen.getByRole("separator").parentElement;
      const styledDiv = panelContainer?.querySelector("[style]");
      expect(styledDiv).toHaveStyle({ height: "350px" });
    });

    it("defaults isOpen when stored value is not a boolean", () => {
      localStorage.setItem("aetharis:skyview", JSON.stringify({ isOpen: "yes", height: 350 }));
      renderPanel();

      // Should not be open
      expect(screen.queryByTestId("aladin-viewer-mock")).not.toBeInTheDocument();
    });
  });

  describe("localStorage error handling", () => {
    it("getItem throws: falls back to defaults, no crash", () => {
      vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
        throw new Error("storage error");
      });

      expect(() => renderPanel()).not.toThrow();
      expect(screen.queryByTestId("aladin-viewer-mock")).not.toBeInTheDocument();

      vi.mocked(Storage.prototype.getItem).mockRestore();
    });

    it("setItem throws on toggle: no crash", async () => {
      const user = userEvent.setup();
      vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
        throw new Error("quota exceeded");
      });

      renderPanel();
      await user.click(screen.getByText("Sky View"));

      // Should still expand without crashing
      expect(screen.getByRole("separator")).toBeInTheDocument();

      vi.mocked(Storage.prototype.setItem).mockRestore();
    });
  });

  describe("hasOpened lazy-mount", () => {
    it("AladinViewer persists through close/reopen cycle", async () => {
      const user = userEvent.setup();
      renderPanel();

      // Open
      await user.click(screen.getByText("Sky View"));
      expect(screen.getByTestId("aladin-viewer-mock")).toBeInTheDocument();

      // Close
      await user.click(screen.getByText("Sky View"));

      // Reopen -- still present because hasOpened stays true
      await user.click(screen.getByText("Sky View"));
      expect(screen.getByTestId("aladin-viewer-mock")).toBeInTheDocument();
    });
  });

  describe("showAnomaliesOnly filter", () => {
    const sources = [
      { source_id: "s1", ra: 10, dec: 20 },
      { source_id: "s2", ra: 11, dec: 21 },
      { source_id: "s3", ra: 12, dec: 22 },
    ];

    it("default: shows sources.length", async () => {
      const user = userEvent.setup();
      renderPanel({ sources: sources as never });

      await user.click(screen.getByText("Sky View"));

      expect(screen.getByText(/3.*Sources/i)).toBeInTheDocument();
    });

    it("anomaliesOnly checked: filters via anomalyMap.has()", async () => {
      const user = userEvent.setup();
      const anomalyMap = new Map([
        ["s1", { score: 0.8, severity: "high" as const, anomaly_count: 2 }],
      ]);

      renderPanel({ sources: sources as never, anomalyMap: anomalyMap as never });

      await user.click(screen.getByText("Sky View"));
      await user.click(screen.getByText("Anomalies only"));

      expect(screen.getByText(/1.*Sources/i)).toBeInTheDocument();
    });

    it("anomalyMap null + anomaliesOnly: shows 0", async () => {
      const user = userEvent.setup();
      renderPanel({ sources: sources as never, anomalyMap: null });

      await user.click(screen.getByText("Sky View"));
      await user.click(screen.getByText("Anomalies only"));

      expect(screen.getByText(/0.*Sources/i)).toBeInTheDocument();
    });
  });

  describe("drag-to-resize", () => {
    it("mouseDown + mouseMove: height updates within bounds", async () => {
      const _user = userEvent.setup();
      localStorage.setItem("aetharis:skyview", JSON.stringify({ isOpen: true, height: 350 }));
      renderPanel();

      const separator = screen.getByRole("separator");

      // Start drag
      fireEvent.mouseDown(separator, { clientY: 350 });

      // Move down by 50px -> height becomes 400
      await act(async () => {
        fireEvent.mouseMove(document, { clientY: 400 });
      });

      const styledDiv = separator.parentElement?.querySelector("[style]");
      expect(styledDiv).toHaveStyle({ height: "400px" });

      // End drag
      fireEvent.mouseUp(document);
    });

    it("clamps to MIN_HEIGHT", async () => {
      localStorage.setItem("aetharis:skyview", JSON.stringify({ isOpen: true, height: 250 }));
      renderPanel();

      const separator = screen.getByRole("separator");

      fireEvent.mouseDown(separator, { clientY: 250 });
      await act(async () => {
        fireEvent.mouseMove(document, { clientY: 50 }); // -200 -> would be 50, clamped to 200
      });

      const styledDiv = separator.parentElement?.querySelector("[style]");
      expect(styledDiv).toHaveStyle({ height: "200px" });

      fireEvent.mouseUp(document);
    });

    it("clamps to MAX_HEIGHT", async () => {
      localStorage.setItem("aetharis:skyview", JSON.stringify({ isOpen: true, height: 500 }));
      renderPanel();

      const separator = screen.getByRole("separator");

      fireEvent.mouseDown(separator, { clientY: 500 });
      await act(async () => {
        fireEvent.mouseMove(document, { clientY: 700 }); // +200 -> would be 700, clamped to 600
      });

      const styledDiv = separator.parentElement?.querySelector("[style]");
      expect(styledDiv).toHaveStyle({ height: "600px" });

      fireEvent.mouseUp(document);
    });

    it("mouseUp: further mouseMove has no effect", async () => {
      localStorage.setItem("aetharis:skyview", JSON.stringify({ isOpen: true, height: 350 }));
      renderPanel();

      const separator = screen.getByRole("separator");

      fireEvent.mouseDown(separator, { clientY: 350 });
      await act(async () => {
        fireEvent.mouseMove(document, { clientY: 400 });
      });
      fireEvent.mouseUp(document);

      const styledDiv = separator.parentElement?.querySelector("[style]");
      expect(styledDiv).toHaveStyle({ height: "400px" });

      // Further move after mouseUp should not change height
      await act(async () => {
        fireEvent.mouseMove(document, { clientY: 500 });
      });
      expect(styledDiv).toHaveStyle({ height: "400px" });
    });
  });

  describe("double-click resets height", () => {
    it("resets to DEFAULT_HEIGHT (350)", async () => {
      localStorage.setItem("aetharis:skyview", JSON.stringify({ isOpen: true, height: 500 }));
      renderPanel();

      const separator = screen.getByRole("separator");
      const styledDiv = separator.parentElement?.querySelector("[style]");
      expect(styledDiv).toHaveStyle({ height: "500px" });

      fireEvent.doubleClick(separator);

      expect(styledDiv).toHaveStyle({ height: "350px" });
    });
  });

  describe("onPositionChange callback", () => {
    it("calls parent callback when provided (via mock AladinViewer)", async () => {
      const user = userEvent.setup();
      const onPositionChange = vi.fn();
      renderPanel({ onPositionChange });

      await user.click(screen.getByText("Sky View"));

      // Trigger the callback via the captured AladinViewer props
      const handler = capturedAladinProps.onPositionChange as (ra: number, dec: number, fov: number) => void;
      act(() => {
        handler(100.5, -20.3, 0.25);
      });

      expect(onPositionChange).toHaveBeenCalledWith(100.5, -20.3, 0.25);
    });

    it("no crash when undefined", async () => {
      renderPanel({ onPositionChange: undefined });

      await userEvent.setup().click(screen.getByText("Sky View"));

      const handler = capturedAladinProps.onPositionChange as (ra: number, dec: number, fov: number) => void;
      expect(() => {
        act(() => {
          handler(100.5, -20.3, 0.25);
        });
      }).not.toThrow();
    });
  });

  describe("select controls", () => {
    it("survey select changes value", async () => {
      const user = userEvent.setup();
      renderPanel();

      await user.click(screen.getByText("Sky View"));

      const surveySelect = screen.getByLabelText(/survey/i);
      await user.selectOptions(surveySelect, "P/2MASS/color");

      expect(surveySelect).toHaveValue("P/2MASS/color");
    });

    it("projection select changes value", async () => {
      const user = userEvent.setup();
      renderPanel();

      await user.click(screen.getByText("Sky View"));

      const projectionSelect = screen.getByLabelText(/projection/i);
      await user.selectOptions(projectionSelect, "TAN");

      expect(projectionSelect).toHaveValue("TAN");
    });
  });

  describe("grid checkbox", () => {
    it("toggles showGrid state", async () => {
      const user = userEvent.setup();
      renderPanel();

      await user.click(screen.getByText("Sky View"));

      const gridCheckbox = screen.getByLabelText(/grid/i);
      expect(gridCheckbox).not.toBeChecked();

      await user.click(gridCheckbox);
      expect(gridCheckbox).toBeChecked();

      await user.click(gridCheckbox);
      expect(gridCheckbox).not.toBeChecked();
    });
  });
});
