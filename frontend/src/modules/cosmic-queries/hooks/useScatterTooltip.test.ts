import { describe, it, expect } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useScatterTooltip } from "./useScatterTooltip";

describe("useScatterTooltip", () => {
  it("initializes with no tooltip visible", () => {
    const { result } = renderHook(() => useScatterTooltip());
    expect(result.current.tooltipOpen).toBe(false);
    expect(result.current.hoveredIdx).toBeNull();
    expect(result.current.tooltipData).toBeUndefined();
  });

  it("shows tooltip on hover with correct data", () => {
    const { result } = renderHook(() => useScatterTooltip());
    const mockEvent = { clientX: 100, clientY: 200 } as React.MouseEvent;
    const data = { source_id: "star-42", x: 1.5, y: -3.2, xLabel: "BP-RP", yLabel: "G" };

    act(() => {
      result.current.handleHover(data, 7, mockEvent);
    });

    expect(result.current.tooltipOpen).toBe(true);
    expect(result.current.hoveredIdx).toBe(7);
    expect(result.current.tooltipData).toEqual(data);
    expect(result.current.tooltipLeft).toBe(100);
    expect(result.current.tooltipTop).toBe(200);
  });

  it("hides tooltip on leave", () => {
    const { result } = renderHook(() => useScatterTooltip());
    const mockEvent = { clientX: 50, clientY: 60 } as React.MouseEvent;

    act(() => {
      result.current.handleHover(
        { x: 1, y: 2, xLabel: "x", yLabel: "y" },
        0,
        mockEvent,
      );
    });
    expect(result.current.tooltipOpen).toBe(true);

    act(() => {
      result.current.handleLeave();
    });
    expect(result.current.tooltipOpen).toBe(false);
    expect(result.current.hoveredIdx).toBeNull();
  });
});
