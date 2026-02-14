import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CoordinateInput from "./CoordinateInput";

const defaultValue = { ra: 83.63, dec: 22.01, radius: 0.1 };

describe("CoordinateInput", () => {
  it("renders RA, Dec, and Radius labels", () => {
    render(<CoordinateInput value={defaultValue} onChange={vi.fn()} />);
    expect(screen.getByLabelText(/RA/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Dec/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Radius/)).toBeInTheDocument();
  });

  it("displays current values", () => {
    render(<CoordinateInput value={defaultValue} onChange={vi.fn()} />);
    expect(screen.getByLabelText(/RA/)).toHaveValue(83.63);
    expect(screen.getByLabelText(/Dec/)).toHaveValue(22.01);
    expect(screen.getByLabelText(/Radius/)).toHaveValue(0.1);
  });

  it("calls onChange with parsed number on RA change", async () => {
    const onChange = vi.fn();
    render(<CoordinateInput value={defaultValue} onChange={onChange} />);
    const raInput = screen.getByLabelText(/RA/) as HTMLInputElement;
    // Simulate native change event with a new value
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(raInput, "100");
    raInput.dispatchEvent(new Event("input", { bubbles: true }));
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ ra: 100, dec: 22.01, radius: 0.1 }),
    );
  });

  it("uses font-data class on inputs", () => {
    render(<CoordinateInput value={defaultValue} onChange={vi.fn()} />);
    expect(screen.getByLabelText(/RA/).className).toContain("font-data");
  });

  it("shows validation errors when provided", () => {
    render(
      <CoordinateInput
        value={defaultValue}
        onChange={vi.fn()}
        errors={{ ra: "RA must be 0-360" }}
      />,
    );
    expect(screen.getByText("RA must be 0-360")).toBeInTheDocument();
  });
});
