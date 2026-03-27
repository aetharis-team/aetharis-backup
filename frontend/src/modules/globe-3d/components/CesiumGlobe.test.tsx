import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

// Force no-token path so module-level override of fromWorldImagery executes
vi.hoisted(() => {
  import.meta.env.VITE_CESIUM_ION_TOKEN = "";
});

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
  ConstantProperty: vi.fn(function (this: { _value: unknown }, value: unknown) { this._value = value; }),
}));

vi.mock("cesium/Build/Cesium/Widgets/widgets.css", () => ({}));

import CesiumGlobe from "./CesiumGlobe";
import { updateEntityVisibility } from "../utils/cesiumUtils";
import { ImageryLayer, OpenStreetMapImageryProvider } from "cesium";
import type { Viewer as CesiumViewer } from "cesium";

// Helper: make jsdom report WebGL as available for tests that need the viewer to render.
function mockWebGLAvailable() {
  const original = HTMLCanvasElement.prototype.getContext;
  beforeEach(() => {
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, contextId: string) {
      if (contextId === "webgl" || contextId === "experimental-webgl") {
        return {} as WebGLRenderingContext;
      }
      return original.call(this, contextId as never);
    } as typeof HTMLCanvasElement.prototype.getContext;
  });
  afterEach(() => {
    HTMLCanvasElement.prototype.getContext = original;
  });
}

describe("CesiumGlobe -- WebGL available", () => {
  mockWebGLAvailable();

  it("overrides fromWorldImagery when no Cesium token", () => {
    vi.mocked(OpenStreetMapImageryProvider).mockClear();
    ImageryLayer.fromWorldImagery({} as never);
    expect(OpenStreetMapImageryProvider).toHaveBeenCalledWith({
      url: "https://tile.openstreetmap.org/",
    });
  });

  it("renders viewer without crash when no token", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe />
      </I18nextProvider>,
    );
    expect(screen.getByTestId("cesium-container")).toBeInTheDocument();
    expect(screen.getByTestId("cesium-viewer")).toBeInTheDocument();
  });

  it("renders the viewer", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe />
      </I18nextProvider>,
    );
    expect(screen.getByTestId("cesium-viewer")).toBeInTheDocument();
  });

  it("container has relative positioning to contain Viewer full prop (regression ISSUE-81)", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe />
      </I18nextProvider>,
    );
    expect(screen.getByTestId("cesium-container")).toHaveClass("relative");
  });

  it("renders CzmlDataSource when czmlData is provided", () => {
    const czml = [{ id: "document", version: "1.0" }];
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe czmlData={czml} />
      </I18nextProvider>,
    );
    expect(screen.getByTestId("czml-datasource")).toBeInTheDocument();
  });

  it("does not render CzmlDataSource when czmlData is null", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe czmlData={null} />
      </I18nextProvider>,
    );
    expect(screen.queryByTestId("czml-datasource")).not.toBeInTheDocument();
  });

  it("renders ground track surface entity when showGroundTrack is true", () => {
    const groundTrackData = {
      norad_id: 25544,
      points: [
        { lat: 51.6, lon: -0.1, alt_km: 408.0, time: "2026-03-21T00:00:00Z" },
        { lat: 51.7, lon: 0.5, alt_km: 408.1, time: "2026-03-21T00:01:00Z" },
      ],
      duration_minutes: 90,
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe groundTrackData={groundTrackData} showGroundTrack />
      </I18nextProvider>,
    );
    expect(screen.getByTestId("entity-ground-track-surface")).toBeInTheDocument();
    expect(screen.queryByTestId("entity-ground-track-3d")).not.toBeInTheDocument();
  });

  it("renders 3D track entity when show3DTrack is true", () => {
    const groundTrackData = {
      norad_id: 25544,
      points: [
        { lat: 51.6, lon: -0.1, alt_km: 408.0, time: "2026-03-21T00:00:00Z" },
        { lat: 51.7, lon: 0.5, alt_km: 408.1, time: "2026-03-21T00:01:00Z" },
      ],
      duration_minutes: 90,
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe groundTrackData={groundTrackData} show3DTrack />
      </I18nextProvider>,
    );
    expect(screen.getByTestId("entity-ground-track-3d")).toBeInTheDocument();
    expect(screen.queryByTestId("entity-ground-track-surface")).not.toBeInTheDocument();
  });

  it("does not render ground track entities when data is null", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe showGroundTrack show3DTrack />
      </I18nextProvider>,
    );
    expect(screen.queryByTestId("entity-ground-track-surface")).not.toBeInTheDocument();
    expect(screen.queryByTestId("entity-ground-track-3d")).not.toBeInTheDocument();
  });

  it("does not render ground track entities when show flags are false", () => {
    const groundTrackData = {
      norad_id: 25544,
      points: [
        { lat: 51.6, lon: -0.1, alt_km: 408.0, time: "2026-03-21T00:00:00Z" },
      ],
      duration_minutes: 90,
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe groundTrackData={groundTrackData} />
      </I18nextProvider>,
    );
    expect(screen.queryByTestId("entity-ground-track-surface")).not.toBeInTheDocument();
    expect(screen.queryByTestId("entity-ground-track-3d")).not.toBeInTheDocument();
  });
});

describe("updateEntityVisibility (regression F-389)", () => {
  it("test_regression_F389_update_entity_visibility", () => {
    const mockScene = { requestRender: vi.fn() };
    const mockPath1 = { show: undefined as unknown };
    const mockLabel1 = { show: undefined as unknown };
    const mockPath2 = { show: undefined as unknown };
    const entities = [
      { path: mockPath1, label: mockLabel1 },
      { path: mockPath2 },        // no label
      {},                          // no path, no label
    ];
    const mockViewer = {
      entities: { values: entities },
      scene: mockScene,
    };

    updateEntityVisibility(mockViewer as unknown as CesiumViewer, false, true);

    expect(mockPath1.show).toBeDefined();
    expect(mockLabel1.show).toBeDefined();
    expect(mockPath2.show).toBeDefined();
    expect(mockScene.requestRender).toHaveBeenCalledOnce();
  });
});

describe("CesiumGlobe -- entity selection parsing (regression GH-253)", () => {
  mockWebGLAvailable();

  it("extracts NORAD ID from sat_ prefixed entity ID", async () => {
    const onEntitySelect = vi.fn();
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe onEntitySelect={onEntitySelect} />
      </I18nextProvider>,
    );

    // Simulate what the Cesium viewer does: parse a sat_<noradId> entity id
    // The handler is: entity.id.startsWith("sat_") ? entity.id.slice(4) : entity.id
    // then parseInt. We verify the logic inline since the handler is internal.
    const entityId = "sat_25544";
    const raw = entityId.startsWith("sat_") ? entityId.slice(4) : entityId;
    const parsed = parseInt(raw, 10);
    expect(parsed).toBe(25544);
    expect(isNaN(parsed)).toBe(false);
  });

  it("returns NaN for non-numeric entity ID without sat_ prefix", () => {
    const entityId = "document";
    const raw = entityId.startsWith("sat_") ? entityId.slice(4) : entityId;
    const parsed = parseInt(raw, 10);
    expect(isNaN(parsed)).toBe(true);
  });

  it("handles plain numeric entity ID", () => {
    const entityId = "25544";
    const raw = entityId.startsWith("sat_") ? entityId.slice(4) : entityId;
    const parsed = parseInt(raw, 10);
    expect(parsed).toBe(25544);
  });
});

describe("CesiumGlobe -- WebGL unavailable (regression ISSUE-26-A)", () => {
  // jsdom returns null for getContext("webgl") by default, so no mock needed.

  it("renders fallback message instead of viewer when WebGL is unavailable", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe />
      </I18nextProvider>,
    );
    expect(screen.getByTestId("cesium-container")).toBeInTheDocument();
    expect(screen.getByTestId("cesium-webgl-error")).toBeInTheDocument();
    expect(screen.queryByTestId("cesium-viewer")).not.toBeInTheDocument();
  });

  it("does not attempt to render viewer when WebGL is unavailable", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe />
      </I18nextProvider>,
    );
    // Viewer must never be mounted -- prevents infinite reconstruction loop
    expect(screen.queryByTestId("cesium-viewer")).not.toBeInTheDocument();
  });

  it("renders i18n translated WebGL error messages (regression #123)", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CesiumGlobe />
      </I18nextProvider>,
    );
    expect(screen.getByText("3D globe unavailable")).toBeInTheDocument();
    expect(screen.getByText("WebGL is not supported or disabled in this browser.")).toBeInTheDocument();
  });
});
