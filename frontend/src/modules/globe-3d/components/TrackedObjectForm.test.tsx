import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import TrackedObjectForm from "./TrackedObjectForm";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

describe("TrackedObjectForm", () => {
  it("renders all fields", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <TrackedObjectForm onSubmit={vi.fn()} onCancel={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByLabelText("NORAD ID")).toBeInTheDocument();
    expect(screen.getByLabelText("Label")).toBeInTheDocument();
    expect(screen.getByLabelText("Color")).toBeInTheDocument();
    expect(screen.getByLabelText("Notes")).toBeInTheDocument();
    expect(screen.getByLabelText("Favorite")).toBeInTheDocument();
  });

  it("submit is disabled when norad_id is empty", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <TrackedObjectForm onSubmit={vi.fn()} onCancel={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByRole("button", { name: "Track" })).toBeDisabled();
  });

  it("calls onSubmit with payload when form submitted", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <TrackedObjectForm onSubmit={onSubmit} onCancel={vi.fn()} />
      </I18nextProvider>,
    );

    await user.type(screen.getByLabelText("NORAD ID"), "25544");
    await user.type(screen.getByLabelText("Label"), "ISS");
    await user.click(screen.getByRole("button", { name: "Track" }));

    expect(onSubmit).toHaveBeenCalledWith(
      expect.objectContaining({
        norad_id: 25544,
        custom_label: "ISS",
      }),
    );
  });
});
