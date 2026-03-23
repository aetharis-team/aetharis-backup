import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { toast } from "sonner";
import RulesTab from "./RulesTab";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

vi.mock("sonner", () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

const mockUseRules = vi.fn();
const mockCreateRule = { mutate: vi.fn(), isPending: false };
const mockUpdateRule = { mutate: vi.fn(), isPending: false };
const mockToggleRule = { mutate: vi.fn(), isPending: false };
const mockDeleteRule = { mutate: vi.fn(), isPending: false };

vi.mock("../hooks", () => ({
  useRules: () => mockUseRules(),
  useCreateRule: () => mockCreateRule,
  useUpdateRule: () => mockUpdateRule,
  useToggleRule: () => mockToggleRule,
  useDeleteRule: () => mockDeleteRule,
}));

vi.mock("@/store/auth", () => ({
  useAuthStore: (selector: (s: { isAdmin: boolean }) => boolean) =>
    selector({ isAdmin: false }),
}));

const sampleRules = [
  {
    id: "r1", name: "High Proper Motion", description: "Preset rule",
    conditions: [{ field: "pm_total", operator: ">", value: 100 }],
    priority: "high", enabled: true, is_preset: true, tags: ["astrometric"],
    created_at: "2026-01-01T00:00:00Z",
  },
  {
    id: "r2", name: "My Custom Rule", description: "User rule",
    conditions: [{ field: "mag_g", operator: "<", value: 15 }],
    priority: "medium", enabled: true, is_preset: false, tags: [],
    created_at: "2026-01-02T00:00:00Z",
  },
];

describe("RulesTab", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseRules.mockReturnValue({ data: sampleRules, isLoading: false });
  });

  it("renders Presets and Custom sections", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RulesTab />
      </I18nextProvider>
    );
    expect(screen.getByText("Presets")).toBeInTheDocument();
    expect(screen.getByText("Custom")).toBeInTheDocument();
  });

  it("renders rule cards with names", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RulesTab />
      </I18nextProvider>
    );
    expect(screen.getByText("High Proper Motion")).toBeInTheDocument();
    expect(screen.getByText("My Custom Rule")).toBeInTheDocument();
  });

  it("shows error alert when useRules query fails", () => {
    mockUseRules.mockReturnValue({ data: undefined, isLoading: false, isError: true });
    render(
      <I18nextProvider i18n={testI18n}>
        <RulesTab />
      </I18nextProvider>
    );
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Failed to load rules");
  });

  it("opens New Rule form on button click", async () => {
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RulesTab />
      </I18nextProvider>
    );
    await user.click(screen.getByRole("button", { name: /new rule/i }));
    expect(screen.getByLabelText(/name/i)).toBeInTheDocument();
  });

  // regression: ISSUE-42-A -- section headings must use text-text-secondary (WCAG AA ratio ~5.9)
  it("regression_ISSUE42A: section headings do not use text-text-tertiary", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RulesTab />
      </I18nextProvider>
    );
    const presetHeading = screen.getByText("Presets").closest("h4");
    const customHeading = screen.getByText("Custom").closest("h4");
    expect(presetHeading).not.toHaveClass("text-text-tertiary");
    expect(presetHeading).toHaveClass("text-text-secondary");
    expect(customHeading).not.toHaveClass("text-text-tertiary");
    expect(customHeading).toHaveClass("text-text-secondary");
  });

  it("calls toggle with onError callback", async () => {
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RulesTab />
      </I18nextProvider>
    );
    const checkboxes = screen.getAllByRole("checkbox", { name: /enable rule/i });
    const customRuleCheckbox = checkboxes.find((cb) => !cb.hasAttribute("disabled"));
    expect(customRuleCheckbox).toBeDefined();
    await user.click(customRuleCheckbox!);
    expect(mockToggleRule.mutate).toHaveBeenCalledWith(
      "r2",
      expect.objectContaining({ onError: expect.any(Function) }),
    );
  });

  it("shows toast on toggle error", async () => {
    mockToggleRule.mutate.mockImplementation((_id: string, opts?: { onError?: () => void }) => {
      opts?.onError?.();
    });
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RulesTab />
      </I18nextProvider>
    );
    const checkboxes = screen.getAllByRole("checkbox", { name: /enable rule/i });
    const customRuleCheckbox = checkboxes.find((cb) => !cb.hasAttribute("disabled"));
    await user.click(customRuleCheckbox!);
    expect(toast.error).toHaveBeenCalledWith("Failed to toggle rule");
  });

  it("calls delete with onError callback", async () => {
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RulesTab />
      </I18nextProvider>
    );
    const removeButton = screen.getByRole("button", { name: /remove/i });
    await user.click(removeButton);
    expect(mockDeleteRule.mutate).toHaveBeenCalledWith(
      "r2",
      expect.objectContaining({ onError: expect.any(Function) }),
    );
  });

  it("shows toast on delete error", async () => {
    mockDeleteRule.mutate.mockImplementation((_id: string, opts?: { onError?: () => void }) => {
      opts?.onError?.();
    });
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <RulesTab />
      </I18nextProvider>
    );
    const removeButton = screen.getByRole("button", { name: /remove/i });
    await user.click(removeButton);
    expect(toast.error).toHaveBeenCalledWith("Failed to delete rule");
  });

  // regression: ISSUE-42-A -- empty-state messages must use text-text-secondary
  it("regression_ISSUE42A: empty state messages do not use text-text-tertiary", () => {
    mockUseRules.mockReturnValue({ data: [], isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <RulesTab />
      </I18nextProvider>
    );
    const emptyMessages = document.querySelectorAll("p.text-text-tertiary");
    expect(emptyMessages).toHaveLength(0);
  });
});
