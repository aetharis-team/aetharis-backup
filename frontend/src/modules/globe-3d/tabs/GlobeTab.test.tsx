import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import GlobeTab from "./GlobeTab";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

vi.mock("resium", () => ({
  Viewer: ({ children }: { children?: React.ReactNode }) => (
    <div data-testid="cesium-viewer">{children}</div>
  ),
  CzmlDataSource: () => <div data-testid="czml-datasource" />,
  Entity: ({ children, id }: { children?: React.ReactNode; id?: string }) => (
    <div data-testid={`entity-${id ?? "unnamed"}`}>{children}</div>
  ),
  PolylineGraphics: () => <div data-testid="polyline-graphics" />,
}));

vi.mock("cesium", () => ({
  Ion: { defaultAccessToken: "" },
  Cartesian3: {
    fromDegrees: vi.fn(() => ({ x: 0, y: 0, z: 0 })),
    fromDegreesArray: vi.fn(() => [{ x: 0, y: 0, z: 0 }]),
    fromDegreesArrayHeights: vi.fn(() => [{ x: 0, y: 0, z: 0 }]),
  },
  Math: { toDegrees: vi.fn((rad: number) => rad * (180 / Math.PI)) },
  Color: {
    CYAN: { withAlpha: vi.fn(() => "cyan-alpha") },
    YELLOW: { withAlpha: vi.fn(() => "yellow-alpha") },
  },
  OpenStreetMapImageryProvider: vi.fn(),
  ImageryLayer: Object.assign(vi.fn(), { fromWorldImagery: vi.fn() }),
}));

vi.mock("cesium/Build/Cesium/Widgets/widgets.css", () => ({}));

// Mock WebGL as available so CesiumGlobe renders the viewer (not the fallback)
const originalGetContext = HTMLCanvasElement.prototype.getContext;
beforeEach(() => {
  HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, contextId: string) {
    if (contextId === "webgl" || contextId === "experimental-webgl") {
      return {} as WebGLRenderingContext;
    }
    return originalGetContext.call(this, contextId as never);
  } as typeof HTMLCanvasElement.prototype.getContext;
});
afterEach(() => {
  HTMLCanvasElement.prototype.getContext = originalGetContext;
});

function createWrapper() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <I18nextProvider i18n={testI18n}>
        <QueryClientProvider client={qc}>{children}</QueryClientProvider>
      </I18nextProvider>
    );
  };
}

const defaultProps = {
  czmlData: null,
  onCzmlLoad: vi.fn(),
  cameraPosition: null,
  onCameraChange: vi.fn(),
  selectedNoradId: null,
  onEntitySelect: vi.fn(),
  flyToVersion: 0,
  onFlyTo: vi.fn(),
};

describe("GlobeTab", () => {
  it("renders CesiumGlobe", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.getByTestId("cesium-viewer")).toBeInTheDocument();
  });

  it("renders CategorySelector", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.getByLabelText("Category")).toBeInTheDocument();
  });

  it("renders OrbitalInfoPanel with empty state when no noradId", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(
      screen.getByText("Select a satellite to view orbital information"),
    ).toBeInTheDocument();
  });

  it("renders Load Category and Load Tracked buttons", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.getByRole("button", { name: "Load Category" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Load Tracked" })).toBeInTheDocument();
  });

  it("renders quick filter buttons (regression #122)", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.getByText("ISS")).toBeInTheDocument();
    expect(screen.getByText("GPS")).toBeInTheDocument();
    expect(screen.getByText("Weather")).toBeInTheDocument();
  });

  it("renders search input (regression #118)", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.getByPlaceholderText("Search by name or NORAD ID...")).toBeInTheDocument();
  });

  it("renders data source selector (regression #115)", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.getByLabelText("Data source")).toBeInTheDocument();
  });

  it("renders object type filter (regression #121)", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.getByLabelText("Object type")).toBeInTheDocument();
  });

  it("renders altitude filter (regression #117)", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.getByLabelText("Altitude (km)")).toBeInTheDocument();
  });

  it("renders max objects slider (regression #116)", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.getByLabelText(/Max objects/)).toBeInTheDocument();
  });

  it("renders display option toggles (regression #119)", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.getByLabelText("Show orbits")).toBeInTheDocument();
    expect(screen.getByLabelText("Show labels")).toBeInTheDocument();
    expect(screen.getByText("Reset view")).toBeInTheDocument();
  });

  it("does not render ground track controls when no satellite selected", () => {
    render(<GlobeTab {...defaultProps} />, { wrapper: createWrapper() });
    expect(screen.queryByLabelText(/Duration/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Resolution/)).not.toBeInTheDocument();
  });
});
