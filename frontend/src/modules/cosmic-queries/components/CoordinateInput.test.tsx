import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import CoordinateInput from "./CoordinateInput";

const defaultValue = { ra: 83.63, dec: 22.01, radius: 0.1 };

describe("CoordinateInput", () => {
  it("renders RA, Dec, and Radius labels", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CoordinateInput value={defaultValue} onChange={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByLabelText(/RA/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Dec/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Radius/)).toBeInTheDocument();
  });

  it("displays current values", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CoordinateInput value={defaultValue} onChange={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByLabelText(/RA/)).toHaveValue(83.63);
    expect(screen.getByLabelText(/Dec/)).toHaveValue(22.01);
    // Radius has a slider (linked to label) + a number input (aria-label);
    // check the number input which holds the exact value
    const radiusInputs = screen.getAllByDisplayValue("0.1");
    expect(radiusInputs.length).toBeGreaterThanOrEqual(1);
  });

  it("calls onChange with parsed number on RA change", async () => {
    const onChange = vi.fn();
    render(
      <I18nextProvider i18n={testI18n}>
        <CoordinateInput value={defaultValue} onChange={onChange} />
      </I18nextProvider>
    );
    const raInput = screen.getByLabelText(/RA/) as HTMLInputElement;
    // Simulate native change event with a new value
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(raInput, "100");
    raInput.dispatchEvent(new Event("input", { bubbles: true }));
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ ra: 100, dec: 22.01, radius: 0.1 }),
    );
  });

  it("uses font-data class on inputs", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CoordinateInput value={defaultValue} onChange={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByLabelText(/RA/).className).toContain("font-data");
  });

  it("shows validation errors when provided", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CoordinateInput
          value={defaultValue}
          onChange={vi.fn()}
          errors={{ ra: "RA must be 0-360" }}
        />
      </I18nextProvider>
    );
    expect(screen.getByText("RA must be 0-360")).toBeInTheDocument();
  });
});
