import { describe, it, expect } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useGlobeFilters } from "./useGlobeFilters";

describe("useGlobeFilters", () => {
  it("returns default filter values", () => {
    const { result } = renderHook(() => useGlobeFilters());
    expect(result.current.category).toBe("stations");
    expect(result.current.maxObjects).toBe(500);
    expect(result.current.altitudePreset).toBe("all");
    expect(result.current.objectType).toBe("all");
    expect(result.current.dataSource).toBe("celestrak");
    expect(result.current.searchQuery).toBe("");
    expect(result.current.activeQuickFilter).toBeNull();
  });

  it("updates category", () => {
    const { result } = renderHook(() => useGlobeFilters());
    act(() => result.current.setCategory("starlink"));
    expect(result.current.category).toBe("starlink");
  });

  it("updates maxObjects", () => {
    const { result } = renderHook(() => useGlobeFilters());
    act(() => result.current.setMaxObjects(1000));
    expect(result.current.maxObjects).toBe(1000);
  });

  it("updates altitudePreset", () => {
    const { result } = renderHook(() => useGlobeFilters());
    act(() => result.current.setAltitudePreset("leo"));
    expect(result.current.altitudePreset).toBe("leo");
  });

  it("updates objectType", () => {
    const { result } = renderHook(() => useGlobeFilters());
    act(() => result.current.setObjectType("debris"));
    expect(result.current.objectType).toBe("debris");
  });

  it("updates dataSource", () => {
    const { result } = renderHook(() => useGlobeFilters());
    act(() => result.current.setDataSource("spacetrack"));
    expect(result.current.dataSource).toBe("spacetrack");
  });

  it("updates searchQuery", () => {
    const { result } = renderHook(() => useGlobeFilters());
    act(() => result.current.setSearchQuery("ISS"));
    expect(result.current.searchQuery).toBe("ISS");
  });

  it("updates activeQuickFilter", () => {
    const { result } = renderHook(() => useGlobeFilters());
    act(() => result.current.setActiveQuickFilter("stations"));
    expect(result.current.activeQuickFilter).toBe("stations");
  });

  describe("buildRequest", () => {
    it("builds a basic request with defaults", () => {
      const { result } = renderHook(() => useGlobeFilters());
      const req = result.current.buildRequest("stations");
      expect(req).toEqual({
        category: "stations",
        max_objects: 500,
        source: "celestrak",
      });
    });

    it("includes object_type when not 'all'", () => {
      const { result } = renderHook(() => useGlobeFilters());
      act(() => result.current.setObjectType("debris"));
      const req = result.current.buildRequest("active");
      expect(req.object_type).toBe("debris");
    });

    it("includes LEO altitude range", () => {
      const { result } = renderHook(() => useGlobeFilters());
      act(() => result.current.setAltitudePreset("leo"));
      const req = result.current.buildRequest("active");
      expect(req.altitude_min).toBe(0);
      expect(req.altitude_max).toBe(2000);
    });

    it("includes MEO altitude range", () => {
      const { result } = renderHook(() => useGlobeFilters());
      act(() => result.current.setAltitudePreset("meo"));
      const req = result.current.buildRequest("active");
      expect(req.altitude_min).toBe(2000);
      expect(req.altitude_max).toBe(35786);
    });

    it("includes GEO altitude range", () => {
      const { result } = renderHook(() => useGlobeFilters());
      act(() => result.current.setAltitudePreset("geo"));
      const req = result.current.buildRequest("active");
      expect(req.altitude_min).toBe(35000);
      expect(req.altitude_max).toBe(36500);
    });

    it("uses updated maxObjects and dataSource", () => {
      const { result } = renderHook(() => useGlobeFilters());
      act(() => {
        result.current.setMaxObjects(1000);
        result.current.setDataSource("spacetrack");
      });
      const req = result.current.buildRequest("starlink");
      expect(req).toEqual({
        category: "starlink",
        max_objects: 1000,
        source: "spacetrack",
      });
    });
  });
});
