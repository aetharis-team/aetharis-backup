import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";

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
}));

vi.mock("cesium/Build/Cesium/Widgets/widgets.css", () => ({}));

import CesiumGlobe from "./CesiumGlobe";

describe("CesiumGlobe", () => {
  it("renders the viewer", () => {
    render(<CesiumGlobe />);
    expect(screen.getByTestId("cesium-viewer")).toBeInTheDocument();
  });

  it("renders CzmlDataSource when czmlData is provided", () => {
    const czml = [{ id: "document", version: "1.0" }];
    render(<CesiumGlobe czmlData={czml} />);
    expect(screen.getByTestId("czml-datasource")).toBeInTheDocument();
  });

  it("does not render CzmlDataSource when czmlData is null", () => {
    render(<CesiumGlobe czmlData={null} />);
    expect(screen.queryByTestId("czml-datasource")).not.toBeInTheDocument();
  });
});
