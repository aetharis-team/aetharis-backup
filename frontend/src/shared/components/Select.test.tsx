import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Select from "./Select";

const options = [
  { value: "a", label: "Alpha" },
  { value: "b", label: "Beta" },
  { value: "c", label: "Gamma" },
];

describe("Select", () => {
  it("renders all options", () => {
    render(<Select options={options} value="a" onChange={vi.fn()} />);
    expect(screen.getByText("Alpha")).toBeInTheDocument();
    expect(screen.getByText("Beta")).toBeInTheDocument();
    expect(screen.getByText("Gamma")).toBeInTheDocument();
  });

  it("shows placeholder when provided", () => {
    render(
      <Select
        options={options}
        value=""
        onChange={vi.fn()}
        placeholder="Pick one"
      />,
    );
    expect(screen.getByText("Pick one")).toBeInTheDocument();
  });

  it("calls onChange with selected value", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<Select options={options} value="a" onChange={onChange} />);
    await user.selectOptions(screen.getByRole("combobox"), "b");
    expect(onChange).toHaveBeenCalledWith("b");
  });

  it("has correct selected value", () => {
    render(<Select options={options} value="b" onChange={vi.fn()} />);
    expect(screen.getByRole("combobox")).toHaveValue("b");
  });
});
