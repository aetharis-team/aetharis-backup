import { describe, it, expect, vi } from "vitest";
import { renderHook, act, cleanup } from "@testing-library/react";
import { useSearchForm } from "./useSearchForm";

const mockT = (key: string) => key;

function renderForm() {
  return renderHook(() =>
    useSearchForm({
      loadedParams: null,
      onParamsConsumed: undefined,
      t: mockT,
    }),
  );
}

describe("useSearchForm", () => {
  it("initializes with default state", () => {
    const { result, unmount } = renderForm();
    expect(result.current.mode).toBe("search");
    expect(result.current.coords).toEqual({ ra: 0, dec: 0, radius: 0.1 });
    expect(result.current.selectedCatalogs).toEqual(["gaia"]);
    expect(result.current.limit).toBe(500);
    expect(result.current.errors).toEqual({});
    expect(result.current.coordsTouched).toBe(false);
    expect(result.current.nlOpen).toBe(false);
    expect(result.current.isDisabled).toBe(true);
    expect(result.current.maxLimit).toBe(10000);
    unmount();
    cleanup();
  });

  it("validate: passes valid coords, rejects invalid ra/dec/radius", () => {
    const { result, unmount } = renderForm();

    // Valid coords pass
    act(() => {
      result.current.setCoords({ ra: 180, dec: 45, radius: 1 });
      result.current.setCoordsTouched(true);
    });
    let valid = false;
    act(() => { valid = result.current.validate(); });
    expect(valid).toBe(true);
    expect(result.current.errors).toEqual({});

    // ra > 360 fails
    act(() => { result.current.setCoords({ ra: 400, dec: 0, radius: 0.1 }); });
    act(() => { valid = result.current.validate(); });
    expect(valid).toBe(false);
    expect(result.current.errors.ra).toBe("cosmicQueries.search.raError");

    // dec > 90 fails
    act(() => { result.current.setCoords({ ra: 0, dec: 100, radius: 0.1 }); });
    act(() => { valid = result.current.validate(); });
    expect(valid).toBe(false);
    expect(result.current.errors.dec).toBe("cosmicQueries.search.decError");

    // radius > 5 fails
    act(() => { result.current.setCoords({ ra: 0, dec: 0, radius: 10 }); });
    act(() => { valid = result.current.validate(); });
    expect(valid).toBe(false);
    expect(result.current.errors.radius).toBe("cosmicQueries.search.radiusError");

    unmount();
    cleanup();
  });

  it("handleNameResolved updates coords and sets coordsTouched", () => {
    const { result, unmount } = renderForm();
    expect(result.current.coordsTouched).toBe(false);
    act(() => { result.current.handleNameResolved(83.633, 22.014); });
    expect(result.current.coords.ra).toBe(83.633);
    expect(result.current.coords.dec).toBe(22.014);
    expect(result.current.coordsTouched).toBe(true);
    unmount();
    cleanup();
  });

  it("handleNLParamsParsed updates coords and catalogs", () => {
    const { result, unmount } = renderForm();
    act(() => {
      result.current.handleNLParamsParsed({
        success: true,
        ra: 10.68,
        dec: 41.27,
        radius_deg: 0.5,
        catalogs: ["sdss", "2mass"],
      });
    });
    expect(result.current.coords).toEqual({ ra: 10.68, dec: 41.27, radius: 0.5 });
    expect(result.current.selectedCatalogs).toEqual(["sdss", "2mass"]);
    expect(result.current.coordsTouched).toBe(true);
    unmount();
    cleanup();
  });

  it("applies loadedParams correctly", () => {
    const onConsumed = vi.fn();
    // Stable references to avoid infinite re-render loop in useEffect
    const params = {
      ra: 45.0,
      dec: -30.0,
      radius: 2.0,
      limit: 1000,
      catalogs: ["panstarrs"],
    };
    const { result, unmount } = renderHook(() =>
      useSearchForm({
        loadedParams: params,
        onParamsConsumed: onConsumed,
        t: mockT,
      }),
    );
    expect(result.current.coords).toEqual({ ra: 45.0, dec: -30.0, radius: 2.0 });
    expect(result.current.limit).toBe(1000);
    expect(result.current.selectedCatalogs).toEqual(["panstarrs"]);
    expect(result.current.coordsTouched).toBe(true);
    expect(onConsumed).toHaveBeenCalled();
    unmount();
    cleanup();
  });

  it("applies crossmatch loadedParams and computes maxLimit by mode", () => {
    // Stable references to avoid infinite re-render loop in useEffect
    const params = {
      ra: 10,
      dec: 20,
      max_sep_arcsec: 5,
      include_sdss: true,
    };
    const { result, unmount } = renderHook(() =>
      useSearchForm({
        loadedParams: params,
        onParamsConsumed: undefined,
        t: mockT,
      }),
    );
    expect(result.current.mode).toBe("crossmatch");
    expect(result.current.crossmatchOpts.max_sep_arcsec).toBe(5);
    expect(result.current.crossmatchOpts.include_sdss).toBe(true);
    // crossmatch mode maxLimit is 5000
    expect(result.current.maxLimit).toBe(5000);
    unmount();
    cleanup();
  });
});
