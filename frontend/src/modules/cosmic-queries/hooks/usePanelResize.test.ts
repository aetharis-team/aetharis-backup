import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { usePanelResize } from "./usePanelResize";

describe("usePanelResize", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  const defaultOpts = {
    storageKey: "test:panel",
    defaultHeight: 350,
    min: 200,
    max: 600,
  };

  it("initializes with closed state and default height", () => {
    const { result } = renderHook(() => usePanelResize(defaultOpts));
    expect(result.current.isOpen).toBe(false);
    expect(result.current.height).toBe(350);
    expect(result.current.hasOpened).toBe(false);
  });

  it("toggles open state", () => {
    const { result } = renderHook(() => usePanelResize(defaultOpts));
    act(() => result.current.handleToggle());
    expect(result.current.isOpen).toBe(true);
    expect(result.current.hasOpened).toBe(true);
  });

  it("persists state to localStorage", () => {
    const { result } = renderHook(() => usePanelResize(defaultOpts));
    act(() => result.current.handleToggle());

    const stored = JSON.parse(localStorage.getItem("test:panel")!);
    expect(stored.isOpen).toBe(true);
    expect(stored.height).toBe(350);
  });

  it("restores state from localStorage", () => {
    localStorage.setItem("test:panel", JSON.stringify({ isOpen: true, height: 400 }));
    const { result } = renderHook(() => usePanelResize(defaultOpts));
    expect(result.current.isOpen).toBe(true);
    expect(result.current.height).toBe(400);
  });

  it("clamps restored height to min/max", () => {
    localStorage.setItem("test:panel", JSON.stringify({ isOpen: false, height: 9999 }));
    const { result } = renderHook(() => usePanelResize(defaultOpts));
    expect(result.current.height).toBe(600);
  });

  it("resets height on double click", () => {
    localStorage.setItem("test:panel", JSON.stringify({ isOpen: true, height: 500 }));
    const { result } = renderHook(() => usePanelResize(defaultOpts));
    expect(result.current.height).toBe(500);
    act(() => result.current.handleDragDoubleClick());
    expect(result.current.height).toBe(350);
  });
});
