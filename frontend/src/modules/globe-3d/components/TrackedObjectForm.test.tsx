import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import TrackedObjectForm from "./TrackedObjectForm";

describe("TrackedObjectForm", () => {
  it("renders all fields", () => {
    render(<TrackedObjectForm onSubmit={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.getByLabelText("NORAD ID")).toBeInTheDocument();
    expect(screen.getByLabelText("Label")).toBeInTheDocument();
    expect(screen.getByLabelText("Color")).toBeInTheDocument();
    expect(screen.getByLabelText("Notes")).toBeInTheDocument();
    expect(screen.getByLabelText("Favorite")).toBeInTheDocument();
  });

  it("submit is disabled when norad_id is empty", () => {
    render(<TrackedObjectForm onSubmit={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Track" })).toBeDisabled();
  });

  it("calls onSubmit with payload when form submitted", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(<TrackedObjectForm onSubmit={onSubmit} onCancel={vi.fn()} />);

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
