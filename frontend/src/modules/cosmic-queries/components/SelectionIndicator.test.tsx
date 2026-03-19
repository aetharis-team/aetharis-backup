import { describe, it, expect, beforeEach } from "vitest";
import { act } from "@testing-library/react";
import { render, screen } from "@/test/test-utils";
import { useCosmicSelectionStore } from "../store/selectionStore";
import SelectionIndicator from "./SelectionIndicator";

describe("SelectionIndicator", () => {
  beforeEach(() => {
    act(() => {
      useCosmicSelectionStore.setState({
        focusedSourceId: null,
        selectedSourceIds: {},
      });
    });
  });

  it("renders nothing when no selection is active", () => {
    render(<SelectionIndicator totalCount={100} />);
    expect(screen.queryByText(/sources selected/)).not.toBeInTheDocument();
  });

  it("renders count when selection is active", () => {
    act(() => useCosmicSelectionStore.getState().selectSources(["s1", "s2", "s3"]));
    render(<SelectionIndicator totalCount={100} />);
    // i18n key with interpolation
    expect(screen.getByText(/3/)).toBeInTheDocument();
  });

  it("renders clear button", () => {
    act(() => useCosmicSelectionStore.getState().selectSources(["s1"]));
    render(<SelectionIndicator totalCount={50} />);
    expect(screen.getByRole("button")).toBeInTheDocument();
  });

  it("clears selection when clear button is clicked", async () => {
    act(() => useCosmicSelectionStore.getState().selectSources(["s1", "s2"]));
    const { user } = { user: (await import("@testing-library/user-event")).default.setup() };
    render(<SelectionIndicator totalCount={50} />);

    await user.click(screen.getByRole("button"));
    expect(useCosmicSelectionStore.getState().selectedSourceIds).toEqual({});
  });
});
