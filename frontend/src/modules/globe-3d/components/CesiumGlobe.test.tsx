import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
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

import CesiumGlobe from "./CesiumGlobe";
import { ImageryLayer, OpenStreetMapImageryProvider } from "cesium";

describe("CesiumGlobe", () => {
  it("overrides fromWorldImagery when no Cesium token", () => {
    // Module-level code in CesiumGlobe.tsx replaces fromWorldImagery
    // because VITE_CESIUM_ION_TOKEN is undefined in test env
    vi.mocked(OpenStreetMapImageryProvider).mockClear();

    // Call the replaced fromWorldImagery
    ImageryLayer.fromWorldImagery({} as never);

    // Verify it creates an OSM provider as fallback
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
});
