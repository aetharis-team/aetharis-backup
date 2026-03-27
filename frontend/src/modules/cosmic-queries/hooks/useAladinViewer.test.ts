import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import type { SurveyId } from "../types";

const mockAladin = {
  gotoRaDec: vi.fn(),
  setFoV: vi.fn(),
  setBaseImageLayer: vi.fn(),
  getFov: vi.fn(() => [0.5, 0.5]),
  getRaDec: vi.fn(() => [83.8, -5.4]),
  addCatalog: vi.fn(),
  on: vi.fn(),
};

const mockA = {
  init: Promise.resolve(),
  aladin: vi.fn(() => mockAladin),
  catalog: vi.fn(() => ({ addSources: vi.fn(), removeAll: vi.fn(), sources: [] })),
  source: vi.fn((ra: number, dec: number, data?: Record<string, unknown>) => ({
    ra,
    dec,
    data: data ?? {},
    select: vi.fn(),
    deselect: vi.fn(),
  })),
};

vi.mock("aladin-lite", () => ({ default: mockA }));

import { useAladinViewer } from "./useAladinViewer";

// jsdom does not implement WebGL -- mock getContext to simulate WebGL2 presence by default
function mockWebGL2Available() {
  const original = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, contextId: string) {
    if (contextId === "webgl2") return {} as WebGL2RenderingContext;
    return original.call(this, contextId as never);
  } as typeof HTMLCanvasElement.prototype.getContext;
  return () => {
    HTMLCanvasElement.prototype.getContext = original;
  };
}

function mockWebGL2Unavailable() {
  const original = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, contextId: string) {
    if (contextId === "webgl2") return null;
    return original.call(this, contextId as never);
  } as typeof HTMLCanvasElement.prototype.getContext;
  return () => {
    HTMLCanvasElement.prototype.getContext = original;
  };
}

describe("useAladinViewer", () => {
  let restoreGetContext: () => void;

  beforeEach(() => {
    vi.clearAllMocks();
    mockA.aladin.mockReturnValue(mockAladin);
    // Simulate WebGL2 available by default for existing tests
    restoreGetContext = mockWebGL2Available();
  });

  afterEach(() => {
    restoreGetContext();
  });

  it("starts in idle status when no container", () => {
    const containerRef = { current: null };
    const { result } = renderHook(() =>
      useAladinViewer({
        containerRef,
        ra: 83.8,
        dec: -5.4,
        survey: "P/DSS2/color",
      }),
    );
    expect(result.current.status).toBe("idle");
  });

  it("transitions to ready when container is available", async () => {
    const div = document.createElement("div");
    const containerRef = { current: div };

    const { result } = renderHook(() =>
      useAladinViewer({
        containerRef,
        ra: 83.8,
        dec: -5.4,
        survey: "P/DSS2/color",
      }),
    );

    // Wait for async init
    await act(async () => {
      await new Promise((r) => setTimeout(r, 10));
    });

    expect(result.current.status).toBe("ready");
    expect(mockA.aladin).toHaveBeenCalledWith(div, expect.objectContaining({
      survey: "P/DSS2/color",
    }));
  });

  it("exposes gotoRaDec that delegates to aladin instance", async () => {
    const div = document.createElement("div");
    const containerRef = { current: div };

    const { result } = renderHook(() =>
      useAladinViewer({
        containerRef,
        ra: 83.8,
        dec: -5.4,
        survey: "P/DSS2/color",
      }),
    );

    await act(async () => {
      await new Promise((r) => setTimeout(r, 10));
    });

    act(() => {
      result.current.gotoRaDec(10, 20);
    });

    expect(mockAladin.gotoRaDec).toHaveBeenCalledWith(10, 20);
  });

  it("exposes setFov that delegates to aladin instance", async () => {
    const div = document.createElement("div");
    const containerRef = { current: div };

    const { result } = renderHook(() =>
      useAladinViewer({
        containerRef,
        ra: 83.8,
        dec: -5.4,
        survey: "P/DSS2/color",
      }),
    );

    await act(async () => {
      await new Promise((r) => setTimeout(r, 10));
    });

    act(() => {
      result.current.setFov(2.0);
    });

    expect(mockAladin.setFoV).toHaveBeenCalledWith(2.0);
  });

  it("calls setBaseImageLayer when survey changes", async () => {
    const div = document.createElement("div");
    const containerRef = { current: div };

    const { result, rerender } = renderHook(
      ({ survey }: { survey: SurveyId }) =>
        useAladinViewer({
          containerRef,
          ra: 83.8,
          dec: -5.4,
          survey,
        }),
      { initialProps: { survey: "P/DSS2/color" as SurveyId } },
    );

    await act(async () => {
      await new Promise((r) => setTimeout(r, 10));
    });

    expect(result.current.status).toBe("ready");

    rerender({ survey: "P/2MASS/color" });

    expect(mockAladin.setBaseImageLayer).toHaveBeenCalledWith("P/2MASS/color");
  });

  describe("regression_ISSUE32A_webgl2_detection", () => {
    it("sets status to no-webgl2 when WebGL2 is unavailable", async () => {
      restoreGetContext();
      restoreGetContext = mockWebGL2Unavailable();

      const div = document.createElement("div");
      const containerRef = { current: div };

      const { result } = renderHook(() =>
        useAladinViewer({
          containerRef,
          ra: 83.8,
          dec: -5.4,
          survey: "P/DSS2/color",
        }),
      );

      await act(async () => {
        await new Promise((r) => setTimeout(r, 10));
      });

      expect(result.current.status).toBe("no-webgl2");
    });

    it("does not call A.aladin when WebGL2 is unavailable", async () => {
      restoreGetContext();
      restoreGetContext = mockWebGL2Unavailable();

      const div = document.createElement("div");
      const containerRef = { current: div };

      renderHook(() =>
        useAladinViewer({
          containerRef,
          ra: 83.8,
          dec: -5.4,
          survey: "P/DSS2/color",
        }),
      );

      await act(async () => {
        await new Promise((r) => setTimeout(r, 10));
      });

      expect(mockA.aladin).not.toHaveBeenCalled();
    });
  });
});
