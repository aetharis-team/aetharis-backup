import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import ParameterSlider from "./ParameterSlider";

describe("ParameterSlider", () => {
  const defaultProps = {
    name: "c0",
    value: 0.22,
    defaultValue: 0.22,
    min: 0,
    max: 1,
    step: 0.01,
    unit: "mag",
    color: "#2196F3",
    onChange: vi.fn(),
  };

  it("renders parameter name and value", () => {
    render(<ParameterSlider {...defaultProps} />);
    expect(screen.getByText("c0")).toBeInTheDocument();
    expect(screen.getByText("0.22")).toBeInTheDocument();
    expect(screen.getByText("mag")).toBeInTheDocument();
  });

  it("renders a range input with correct attributes", () => {
    render(<ParameterSlider {...defaultProps} />);
    const slider = screen.getByRole("slider");
    expect(slider).toHaveAttribute("min", "0");
    expect(slider).toHaveAttribute("max", "1");
    expect(slider).toHaveAttribute("step", "0.01");
  });

  it("calls onChange when slider value changes", () => {
    const onChange = vi.fn();
    render(<ParameterSlider {...defaultProps} onChange={onChange} />);
    const slider = screen.getByRole("slider");
    fireEvent.change(slider, { target: { value: "0.5" } });
    expect(onChange).toHaveBeenCalledWith(0.5);
  });

  it("shows reset button when value differs from default", () => {
    render(<ParameterSlider {...defaultProps} value={0.5} />);
    expect(screen.getByRole("button", { name: /reset/i })).toBeInTheDocument();
  });

  it("hides reset button when value equals default", () => {
    render(<ParameterSlider {...defaultProps} />);
    expect(screen.queryByRole("button", { name: /reset/i })).not.toBeInTheDocument();
  });

  it("calls onChange with defaultValue on reset click", () => {
    const onChange = vi.fn();
    render(<ParameterSlider {...defaultProps} value={0.5} onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: /reset/i }));
    expect(onChange).toHaveBeenCalledWith(0.22);
  });

  it("applies color to the parameter name", () => {
    render(<ParameterSlider {...defaultProps} />);
    const nameEl = screen.getByText("c0");
    expect(nameEl.style.color).toBe("rgb(33, 150, 243)");
  });
});
