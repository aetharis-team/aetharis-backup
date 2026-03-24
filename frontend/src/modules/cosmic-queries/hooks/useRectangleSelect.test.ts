import { describe, it, expect, vi } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useRectangleSelect } from "./useRectangleSelect";
import type { RectangleSelectOptions } from "./useRectangleSelect";

interface TestPoint {
  id: string | undefined;
  x: number;
  y: number;
}

function makeSvgRef(rect = { left: 0, top: 0, right: 600, bottom: 400, width: 600, height: 400 }) {
  const element = { getBoundingClientRect: () => rect } as unknown as SVGSVGElement;
  return { current: element };
}

function makeOptions(overrides: Partial<RectangleSelectOptions<TestPoint>> = {}): RectangleSelectOptions<TestPoint> {
  return {
    interactionMode: "select",
    svgRef: makeSvgRef(),
    margin: { top: 20, left: 60 },
    xScale: { invert: (px: number) => px / 100 },
    yScale: { invert: (px: number) => px / 100 },
    data: [
      { id: "a", x: 0.5, y: 0.5 },
      { id: "b", x: 1.5, y: 1.5 },
      { id: "c", x: 2.5, y: 2.5 },
    ],
    getX: (p) => p.x,
    getY: (p) => p.y,
    getId: (p) => p.id,
    onSelect: vi.fn(),
    ...overrides,
  };
}

function mouseEvent(clientX: number, clientY: number): React.MouseEvent {
  return { clientX, clientY } as React.MouseEvent;
}

describe("useRectangleSelect", () => {
  it("initializes with no selection rect", () => {
    const { result } = renderHook(() => useRectangleSelect(makeOptions()));
    expect(result.current.selectionRect).toBeNull();
  });

  it("ignores mouse events when interactionMode is pan", () => {
    const opts = makeOptions({ interactionMode: "pan" });
    const { result } = renderHook(() => useRectangleSelect(opts));

    act(() => {
      result.current.handleMouseDown(mouseEvent(100, 100));
    });

    expect(result.current.selectionRect).toBeNull();
  });

  it("tracks rectangle during drag in select mode", () => {
    const opts = makeOptions();
    const { result } = renderHook(() => useRectangleSelect(opts));

    act(() => {
      // clientX=160, clientY=120 -> x=160-0-60=100, y=120-0-20=100
      result.current.handleMouseDown(mouseEvent(160, 120));
    });

    act(() => {
      // clientX=260, clientY=220 -> x=200, y=200
      result.current.handleMouseMove(mouseEvent(260, 220));
    });

    expect(result.current.selectionRect).toEqual({
      x: 100,
      y: 100,
      width: 100,
      height: 100,
    });
  });

  it("computes correct selection rect when start > end", () => {
    const opts = makeOptions();
    const { result } = renderHook(() => useRectangleSelect(opts));

    act(() => {
      result.current.handleMouseDown(mouseEvent(260, 220));
    });

    act(() => {
      result.current.handleMouseMove(mouseEvent(160, 120));
    });

    expect(result.current.selectionRect).toEqual({
      x: 100,
      y: 100,
      width: 100,
      height: 100,
    });
  });

  it("calls onSelect with matched IDs on mouse-up", () => {
    // scale.invert: px/100, so pixel rect 0-200 maps to data range 0-2
    // points a(0.5,0.5) and b(1.5,1.5) are in range, c(2.5,2.5) is out
    const onSelect = vi.fn();
    const opts = makeOptions({ onSelect });
    const { result } = renderHook(() => useRectangleSelect(opts));

    act(() => {
      // x=0, y=0 in plot coords
      result.current.handleMouseDown(mouseEvent(60, 20));
    });

    act(() => {
      // x=200, y=200 in plot coords -> data range 0-2
      result.current.handleMouseMove(mouseEvent(260, 220));
    });

    act(() => {
      result.current.handleMouseUp();
    });

    expect(onSelect).toHaveBeenCalledWith(["a", "b"]);
  });

  it("does not call onSelect when no points in rectangle", () => {
    const onSelect = vi.fn();
    // Data point at x=5, y=5 which is outside any small rectangle
    const opts = makeOptions({
      onSelect,
      data: [{ id: "far", x: 5, y: 5 }],
    });
    const { result } = renderHook(() => useRectangleSelect(opts));

    act(() => {
      result.current.handleMouseDown(mouseEvent(60, 20));
    });

    act(() => {
      result.current.handleMouseMove(mouseEvent(110, 70));
    });

    act(() => {
      result.current.handleMouseUp();
    });

    expect(onSelect).not.toHaveBeenCalled();
  });

  it("does not call onSelect when callback is undefined", () => {
    const opts = makeOptions({ onSelect: undefined });
    const { result } = renderHook(() => useRectangleSelect(opts));

    act(() => {
      result.current.handleMouseDown(mouseEvent(60, 20));
    });

    act(() => {
      result.current.handleMouseMove(mouseEvent(260, 220));
    });

    // Should not throw
    act(() => {
      result.current.handleMouseUp();
    });

    expect(result.current.selectionRect).toBeNull();
  });

  it("resets rectangle state after mouse-up", () => {
    const opts = makeOptions();
    const { result } = renderHook(() => useRectangleSelect(opts));

    act(() => {
      result.current.handleMouseDown(mouseEvent(160, 120));
    });

    act(() => {
      result.current.handleMouseMove(mouseEvent(260, 220));
    });

    expect(result.current.selectionRect).not.toBeNull();

    act(() => {
      result.current.handleMouseUp();
    });

    expect(result.current.selectionRect).toBeNull();
  });

  it("excludes points with undefined ID", () => {
    const onSelect = vi.fn();
    const opts = makeOptions({
      onSelect,
      data: [
        { id: "valid", x: 0.5, y: 0.5 },
        { id: undefined, x: 0.5, y: 0.5 },
      ],
    });
    const { result } = renderHook(() => useRectangleSelect(opts));

    act(() => {
      result.current.handleMouseDown(mouseEvent(60, 20));
    });

    act(() => {
      result.current.handleMouseMove(mouseEvent(260, 220));
    });

    act(() => {
      result.current.handleMouseUp();
    });

    expect(onSelect).toHaveBeenCalledWith(["valid"]);
  });
});
