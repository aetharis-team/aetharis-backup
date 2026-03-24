import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { toast, Toaster } from "sonner";
import { testI18n } from "@/test/test-utils";
import { OverrideCard } from "./OverrideCard";

vi.mock("react-katex", () => ({
  InlineMath: ({ math }: { math: string }) => <span>{math}</span>,
  BlockMath: ({ math }: { math: string }) => <div>{math}</div>,
}));

const mockUpdateMutate = vi.fn();
const mockDeleteMutate = vi.fn();
const mockUseModuleFormulas = vi.fn();

vi.mock("@/features/formulas/hooks", () => ({
  useModuleFormulas: (...args: unknown[]) => mockUseModuleFormulas(...args),
  useUpdateOverride: () => ({ mutate: mockUpdateMutate, isPending: false }),
  useDeleteOverride: () => ({ mutate: mockDeleteMutate, isPending: false }),
  useUserOverrides: () => ({ data: [], isLoading: false, error: null }),
  formulaKeys: {
    all: ["formulas"],
    module: (m: string) => ["formulas", "module", m],
    overrides: () => ["formulas", "overrides"],
  },
}));

const baseFormula = {
  id: "f1",
  key: "launch_risk.drag",
  name: "Drag Formula",
  expression: "cd * A",
  latex: "C_d",
  category: "aero",
  module: "launch_risk",
  parameters: {
    cd: { default: 2.0, min: 0, max: 5, step: 0.1, unit: "N/m2" },
  },
  is_system: true,
  version: 1,
  created_at: "2026-01-01",
  updated_at: null,
  validity_range_min: null,
  validity_range_max: null,
  source: "",
};

const override = {
  id: "o1",
  user_id: "u1",
  formula_key: "launch_risk.drag",
  parameters: { cd: 2.5 },
  created_at: "2026-01-01",
  updated_at: "2026-01-02",
};

function createWrapper() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <I18nextProvider i18n={testI18n}>
        <QueryClientProvider client={qc}>
          <Toaster />
          <MemoryRouter>{children}</MemoryRouter>
        </QueryClientProvider>
      </I18nextProvider>
    );
  };
}

function renderCard() {
  return render(<OverrideCard override={override} />, {
    wrapper: createWrapper(),
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  mockUseModuleFormulas.mockReturnValue({
    data: [baseFormula],
    isLoading: false,
  });
});

describe("OverrideCard", () => {
  it("toggles edit mode on Edit button click", async () => {
    const user = userEvent.setup();
    renderCard();

    // View mode: Edit button visible, no Cancel
    expect(screen.getByText("Edit")).toBeInTheDocument();
    expect(screen.queryByText("Cancel")).not.toBeInTheDocument();

    await user.click(screen.getByText("Edit"));

    // Edit mode: Save + Cancel visible, slider renders
    expect(screen.getByText("Save")).toBeInTheDocument();
    expect(screen.getByText("Cancel")).toBeInTheDocument();
    expect(screen.getByRole("slider", { name: "cd" })).toBeInTheDocument();
  });

  it("resets localParams to server values on Cancel", async () => {
    const user = userEvent.setup();
    renderCard();

    await user.click(screen.getByText("Edit"));

    // Change slider value
    fireEvent.change(screen.getByRole("slider", { name: "cd" }), {
      target: { value: "4.0" },
    });
    expect(screen.getByRole("slider", { name: "cd" })).toHaveValue("4");

    // Cancel -> back to view mode with original value
    await user.click(screen.getByText("Cancel"));

    expect(screen.queryByText("Cancel")).not.toBeInTheDocument();
    // In view mode, the value is displayed as text (2.5, the server value)
    expect(screen.getByText("2.5")).toBeInTheDocument();
  });

  it("calls updateOverride.mutate on Save with success toast", async () => {
    const toastSpy = vi.spyOn(toast, "success");
    mockUpdateMutate.mockImplementation(
      (_data: unknown, opts?: { onSuccess?: () => void }) => {
        opts?.onSuccess?.();
      },
    );

    const user = userEvent.setup();
    renderCard();

    await user.click(screen.getByText("Edit"));
    await user.click(screen.getByText("Save"));

    expect(mockUpdateMutate).toHaveBeenCalledWith(
      { key: "launch_risk.drag", parameters: { cd: 2.5 } },
      expect.objectContaining({ onSuccess: expect.any(Function) }),
    );
    expect(toastSpy).toHaveBeenCalledWith("Override updated.");
    toastSpy.mockRestore();
  });

  it("calls deleteOverride.mutate on Delete with success toast", async () => {
    const toastSpy = vi.spyOn(toast, "success");
    mockDeleteMutate.mockImplementation(
      (_key: unknown, opts?: { onSuccess?: () => void }) => {
        opts?.onSuccess?.();
      },
    );

    const user = userEvent.setup();
    renderCard();

    await user.click(screen.getByText("Delete"));

    expect(mockDeleteMutate).toHaveBeenCalledWith(
      "launch_risk.drag",
      expect.objectContaining({ onSuccess: expect.any(Function) }),
    );
    expect(toastSpy).toHaveBeenCalledWith("Override removed.");
    toastSpy.mockRestore();
  });

  it("resets parameter to default value via handleReset", async () => {
    const user = userEvent.setup();
    renderCard();

    await user.click(screen.getByText("Edit"));

    // Slider shows 2.5 (modified from default 2.0), reset button should be visible
    const resetButton = screen.getByRole("button", { name: /reset/i });
    await user.click(resetButton);

    // After reset, slider should be at default value 2.0
    expect(screen.getByRole("slider", { name: "cd" })).toHaveValue("2");
  });

  it("shows modified visual distinction for non-default values", () => {
    renderCard();

    // cd=2.5 differs from default=2.0 -> should have text-stellar class
    const valueElement = screen.getByText("2.5");
    expect(valueElement).toHaveClass("text-stellar");

    // Should show default value hint
    expect(screen.getByText("(default: 2)")).toBeInTheDocument();
  });

  it("shows text-text-primary for default values", () => {
    const defaultOverride = {
      ...override,
      parameters: { cd: 2.0 },
    };
    render(<OverrideCard override={defaultOverride} />, {
      wrapper: createWrapper(),
    });

    const valueElement = screen.getByText("2");
    expect(valueElement).toHaveClass("text-text-primary");
    expect(screen.queryByText(/default:/)).not.toBeInTheDocument();
  });

  it("shows error toast on save failure", async () => {
    const toastErrorSpy = vi.spyOn(toast, "error");
    mockUpdateMutate.mockImplementation(
      (_data: unknown, opts?: { onError?: () => void }) => {
        opts?.onError?.();
      },
    );

    const user = userEvent.setup();
    renderCard();

    await user.click(screen.getByText("Edit"));
    await user.click(screen.getByText("Save"));

    expect(toastErrorSpy).toHaveBeenCalledWith("Failed to update override.");
    toastErrorSpy.mockRestore();
  });

  it("shows error toast on delete failure", async () => {
    const toastErrorSpy = vi.spyOn(toast, "error");
    mockDeleteMutate.mockImplementation(
      (_key: unknown, opts?: { onError?: () => void }) => {
        opts?.onError?.();
      },
    );

    const user = userEvent.setup();
    renderCard();

    await user.click(screen.getByText("Delete"));

    expect(toastErrorSpy).toHaveBeenCalledWith("Failed to remove override.");
    toastErrorSpy.mockRestore();
  });
});
