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
}));

vi.mock("cesium", () => ({
  Ion: { defaultAccessToken: "" },
  Cartesian3: { fromDegrees: vi.fn(() => ({ x: 0, y: 0, z: 0 })) },
  Math: { toDegrees: vi.fn((rad: number) => rad * (180 / Math.PI)) },
  OpenStreetMapImageryProvider: vi.fn(),
  ImageryLayer: Object.assign(vi.fn(), { fromWorldImagery: vi.fn() }),
}));

vi.mock("cesium/Build/Cesium/Widgets/widgets.css", () => ({}));

// Mock WebGL as available so CesiumGlobe renders the viewer (not the fallback)
const originalGetContext = HTMLCanvasElement.prototype.getContext;
beforeEach(() => {
  HTMLCanvasElement.prototype.getContext = function (contextId: string) {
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
});
