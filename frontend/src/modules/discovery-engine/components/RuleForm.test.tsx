import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import RuleForm from "./RuleForm";

describe("RuleForm", () => {
  it("renders name, description, and priority inputs", () => {
    render(<RuleForm onSubmit={vi.fn()} />);
    expect(screen.getByLabelText(/name/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/description/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/priority/i)).toBeInTheDocument();
  });

  it("allows adding a condition row", async () => {
    const user = userEvent.setup();
    render(<RuleForm onSubmit={vi.fn()} />);
    await user.click(screen.getByRole("button", { name: /add condition/i }));
    expect(screen.getAllByPlaceholderText(/field/i).length).toBe(2);
  });

  it("submits form with valid data", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(<RuleForm onSubmit={onSubmit} />);
    await user.type(screen.getByLabelText(/name/i), "My Rule");
    await user.type(screen.getAllByPlaceholderText(/field/i)[0]!, "pm_total");
    await user.type(screen.getAllByPlaceholderText(/value/i)[0]!, "50");
    await user.click(screen.getByRole("button", { name: /create rule/i }));
    expect(onSubmit).toHaveBeenCalledWith(
      expect.objectContaining({
        name: "My Rule",
        conditions: expect.arrayContaining([
          expect.objectContaining({ field: "pm_total" }),
        ]),
      }),
    );
  });
});
