import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import CrossmatchOptions from "./CrossmatchOptions";
import { defaultCrossmatchOptions } from "../types";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string) => key,
  }),
}));

describe("CrossmatchOptions", () => {
  it("renders all catalog checkboxes", () => {
    const onChange = vi.fn();
    render(<CrossmatchOptions opts={defaultCrossmatchOptions} onChange={onChange} />);

    expect(screen.getByLabelText("2MASS")).toBeInTheDocument();
    expect(screen.getByLabelText("SDSS")).toBeInTheDocument();
    expect(screen.getByLabelText("AllWISE")).toBeInTheDocument();
    expect(screen.getByLabelText("Pan-STARRS")).toBeInTheDocument();
    expect(screen.getByLabelText("GALEX")).toBeInTheDocument();
    expect(screen.getByLabelText("APASS")).toBeInTheDocument();
    expect(screen.getByLabelText("Hipparcos")).toBeInTheDocument();
  });

  it("reflects default checked state", () => {
    const onChange = vi.fn();
    render(<CrossmatchOptions opts={defaultCrossmatchOptions} onChange={onChange} />);

    const mass = screen.getByLabelText("2MASS") as HTMLInputElement;
    expect(mass.checked).toBe(true);

    const sdss = screen.getByLabelText("SDSS") as HTMLInputElement;
    expect(sdss.checked).toBe(false);
  });

  it("calls onChange when checkbox is toggled", () => {
    const onChange = vi.fn();
    render(<CrossmatchOptions opts={defaultCrossmatchOptions} onChange={onChange} />);

    fireEvent.click(screen.getByLabelText("SDSS"));
    expect(onChange).toHaveBeenCalledTimes(1);
  });
});
