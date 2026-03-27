import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import Globe3DPage from "./Globe3DPage";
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

vi.mock("@/api/client", () => ({
  apiClient: {
    get: vi.fn().mockResolvedValue({ data: [] }),
    post: vi.fn().mockResolvedValue({ data: {} }),
    put: vi.fn().mockResolvedValue({ data: {} }),
    delete: vi.fn().mockResolvedValue({ data: null }),
  },
}));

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
        <QueryClientProvider client={qc}>
          <MemoryRouter>{children}</MemoryRouter>
        </QueryClientProvider>
      </I18nextProvider>
    );
  };
}

describe("Globe3DPage", () => {
  it("renders title and 3 tabs", () => {
    render(<Globe3DPage />, { wrapper: createWrapper() });
    expect(screen.getByText("Globe 3D")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Globe" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Tracked" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Views" })).toBeInTheDocument();
  });

  it("defaults to Globe tab active", () => {
    render(<Globe3DPage />, { wrapper: createWrapper() });
    expect(screen.getByRole("tab", { name: "Globe" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("cesium-viewer")).toBeInTheDocument();
  });

  it("switches to Tracked tab", async () => {
    const user = userEvent.setup();
    render(<Globe3DPage />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("tab", { name: "Tracked" }));
    expect(screen.getByRole("tab", { name: "Tracked" })).toHaveAttribute("aria-selected", "true");
  });

  it("switches to Views tab", async () => {
    const user = userEvent.setup();
    render(<Globe3DPage />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("tab", { name: "Views" }));
    expect(screen.getByRole("tab", { name: "Views" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("Save Current View")).toBeInTheDocument();
  });
});
