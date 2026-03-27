import { describe, it, expect, vi, beforeEach } from "vitest";
import { act } from "@testing-library/react";
import { render, screen } from "@/test/test-utils";
import { useCosmicSelectionStore } from "../store/selectionStore";
import SourcePicker from "./SourcePicker";

vi.mock("@/api/client", () => ({
  apiClient: {
    post: vi.fn().mockRejectedValue(new Error("mock")),
  },
}));

describe("SourcePicker", () => {
  beforeEach(() => {
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  it("renders nothing when no results", () => {
    render(<SourcePicker queryResults={null} />);
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  });

  it("renders nothing when results have no data", () => {
    const results = { success: true, count: 0, total_fetched: 0, is_truncated: false, has_more: false, data: [] };
    render(<SourcePicker queryResults={results} />);
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  });

  it("renders source picker with available sources", () => {
    const results = {
      success: true,
      count: 2,
      total_fetched: 2,
      is_truncated: false,
      has_more: false,
      data: [
        { source_id: "star-1", phot_g_mean_mag: 10.0, parallax: 50, bp_rp: 0.5 },
        { source_id: "star-2", phot_g_mean_mag: 12.0, parallax: 20, bp_rp: 1.2 },
      ],
    };
    render(<SourcePicker queryResults={results} />);
    const select = screen.getByRole("combobox");
    expect(select).toBeInTheDocument();
    const options = select.querySelectorAll("option");
    expect(options.length).toBe(3); // placeholder + 2 sources
  });

  it("updates focused source when picker changes", () => {
    const results = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "star-42", phot_g_mean_mag: 10.0, parallax: 50, bp_rp: 0.5 }],
    };
    render(<SourcePicker queryResults={results} />);
    const select = screen.getByRole("combobox") as HTMLSelectElement;
    act(() => {
      select.value = "star-42";
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    expect(useCosmicSelectionStore.getState().focusedSourceId).toBe("star-42");
  });

  it("prefers crossmatchResults via derived queryResults", () => {
    const crossmatch = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "x1", phot_g_mean_mag: 10, parallax: 50, bp_rp: 0.5 }],
    };
    render(<SourcePicker queryResults={crossmatch} />);
    const select = screen.getByRole("combobox");
    const options = select.querySelectorAll("option");
    expect(options[1]?.textContent).toContain("x1");
  });

  it("uses DESIGNATION as label when available", () => {
    const results = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [{ source_id: "s1", DESIGNATION: "HD 12345" }],
    };
    render(<SourcePicker queryResults={results} />);
    const select = screen.getByRole("combobox");
    const options = select.querySelectorAll("option");
    expect(options[1]?.textContent).toContain("HD 12345");
  });

  it("falls back to SOURCE_ID key variants", () => {
    const results = {
      success: true,
      count: 1,
      total_fetched: 1,
      is_truncated: false,
      has_more: false,
      data: [{ SOURCE_ID: "gaia-99" }],
    };
    render(<SourcePicker queryResults={results} />);
    const select = screen.getByRole("combobox");
    const options = select.querySelectorAll("option");
    expect(options[1]?.textContent).toContain("gaia-99");
  });
});
