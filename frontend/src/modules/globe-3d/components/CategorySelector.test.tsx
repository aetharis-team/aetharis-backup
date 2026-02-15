import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CategorySelector from "./CategorySelector";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

describe("CategorySelector", () => {
  it("renders select with categories", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CategorySelector value="stations" onChange={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByLabelText("Category")).toBeInTheDocument();
    expect(screen.getByRole("combobox")).toHaveValue("stations");
    expect(screen.getByText("Space Stations")).toBeInTheDocument();
    expect(screen.getByText("Active Satellites")).toBeInTheDocument();
  });

  it("calls onChange when selection changes", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <CategorySelector value="stations" onChange={onChange} />
      </I18nextProvider>,
    );
    await user.selectOptions(screen.getByRole("combobox"), "weather");
    expect(onChange).toHaveBeenCalledWith("weather");
  });
});
