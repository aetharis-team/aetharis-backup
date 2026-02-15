import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CategorySelector from "./CategorySelector";

describe("CategorySelector", () => {
  it("renders select with categories", () => {
    render(<CategorySelector value="stations" onChange={vi.fn()} />);
    expect(screen.getByLabelText("Category")).toBeInTheDocument();
    expect(screen.getByRole("combobox")).toHaveValue("stations");
    expect(screen.getByText("Space Stations")).toBeInTheDocument();
    expect(screen.getByText("Active Satellites")).toBeInTheDocument();
  });

  it("calls onChange when selection changes", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<CategorySelector value="stations" onChange={onChange} />);
    await user.selectOptions(screen.getByRole("combobox"), "weather");
    expect(onChange).toHaveBeenCalledWith("weather");
  });
});
