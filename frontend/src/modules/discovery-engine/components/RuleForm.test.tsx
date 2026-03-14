import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import RuleForm from "./RuleForm";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

describe("RuleForm", () => {
  it("EMPTY_CONDITION generates a valid UUID _id without crypto.randomUUID (regression ISSUE-70)", () => {
    // Simulate HTTP context where crypto.randomUUID may be undefined
    const original = crypto.randomUUID;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (crypto as any).randomUUID = undefined;
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleForm onSubmit={vi.fn()} />
      </I18nextProvider>
    );
    // If EMPTY_CONDITION crashes, render would throw -- this assertion just confirms no crash
    expect(screen.getByLabelText(/name/i)).toBeInTheDocument();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (crypto as any).randomUUID = original;
  });

  it("renders name, description, and priority inputs", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleForm onSubmit={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByLabelText(/name/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/description/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/priority/i)).toBeInTheDocument();
  });

  it("allows adding a condition row", async () => {
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleForm onSubmit={vi.fn()} />
      </I18nextProvider>
    );
    await user.click(screen.getByRole("button", { name: /add condition/i }));
    expect(screen.getAllByPlaceholderText(/field/i).length).toBe(2);
  });

  it("submits form with valid data", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RuleForm onSubmit={onSubmit} />
      </I18nextProvider>
    );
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
