import { describe, it, expect } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { usePOIsFilters } from "./usePOIsFilters";

describe("usePOIsFilters", () => {
  it("returns default filter values", () => {
    const { result } = renderHook(() => usePOIsFilters());
    expect(result.current.statusFilter).toBe("all");
    expect(result.current.minScore).toBe("");
    expect(result.current.sortField).toBe("score");
    expect(result.current.sortDesc).toBe(true);
    expect(result.current.offset).toBe(0);
    expect(result.current.pageSize).toBe(20);
  });

  it("returns default appliedFilters", () => {
    const { result } = renderHook(() => usePOIsFilters());
    expect(result.current.appliedFilters).toEqual({
      limit: 20,
      offset: 0,
      order_by: "score",
      descending: true,
    });
  });

  it("updates statusFilter", () => {
    const { result } = renderHook(() => usePOIsFilters());
    act(() => result.current.setStatusFilter("reviewed"));
    expect(result.current.statusFilter).toBe("reviewed");
  });

  it("updates minScore", () => {
    const { result } = renderHook(() => usePOIsFilters());
    act(() => result.current.setMinScore("50"));
    expect(result.current.minScore).toBe("50");
  });

  it("updates sortField", () => {
    const { result } = renderHook(() => usePOIsFilters());
    act(() => result.current.setSortField("created_at"));
    expect(result.current.sortField).toBe("created_at");
  });

  it("updates sortDesc", () => {
    const { result } = renderHook(() => usePOIsFilters());
    act(() => result.current.setSortDesc(false));
    expect(result.current.sortDesc).toBe(false);
  });

  describe("handleApply", () => {
    it("builds filters with defaults", () => {
      const { result } = renderHook(() => usePOIsFilters());
      act(() => result.current.handleApply());
      expect(result.current.appliedFilters).toEqual({
        limit: 20,
        offset: 0,
        order_by: "score",
        descending: true,
      });
    });

    it("includes status when not 'all'", () => {
      const { result } = renderHook(() => usePOIsFilters());
      act(() => result.current.setStatusFilter("new"));
      act(() => result.current.handleApply());
      expect(result.current.appliedFilters).toEqual(
        expect.objectContaining({ status: "new" }),
      );
    });

    it("includes min_score when set", () => {
      const { result } = renderHook(() => usePOIsFilters());
      act(() => result.current.setMinScore("42.5"));
      act(() => result.current.handleApply());
      expect(result.current.appliedFilters).toEqual(
        expect.objectContaining({ min_score: 42.5 }),
      );
    });

    it("uses current sort settings", () => {
      const { result } = renderHook(() => usePOIsFilters());
      act(() => {
        result.current.setSortField("created_at");
        result.current.setSortDesc(false);
      });
      act(() => result.current.handleApply());
      expect(result.current.appliedFilters).toEqual(
        expect.objectContaining({ order_by: "created_at", descending: false }),
      );
    });

    it("resets offset to 0", () => {
      const { result } = renderHook(() => usePOIsFilters());
      act(() => result.current.handleNext());
      expect(result.current.offset).toBe(20);
      act(() => result.current.handleApply());
      expect(result.current.offset).toBe(0);
    });
  });

  describe("pagination", () => {
    it("handleNext increments offset by pageSize", () => {
      const { result } = renderHook(() => usePOIsFilters());
      act(() => result.current.handleNext());
      expect(result.current.offset).toBe(20);
      act(() => result.current.handleNext());
      expect(result.current.offset).toBe(40);
    });

    it("handlePrev decrements offset by pageSize", () => {
      const { result } = renderHook(() => usePOIsFilters());
      act(() => result.current.handleNext());
      act(() => result.current.handleNext());
      expect(result.current.offset).toBe(40);
      act(() => result.current.handlePrev());
      expect(result.current.offset).toBe(20);
    });

    it("handlePrev clamps offset to 0", () => {
      const { result } = renderHook(() => usePOIsFilters());
      act(() => result.current.handlePrev());
      expect(result.current.offset).toBe(0);
    });
  });
});
