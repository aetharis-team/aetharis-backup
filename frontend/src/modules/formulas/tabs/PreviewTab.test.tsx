import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import PreviewTab from "./PreviewTab";

vi.mock("react-katex", () => ({
  InlineMath: ({ math }: { math: string }) => <span>{math}</span>,
  BlockMath: ({ math }: { math: string }) => <div>{math}</div>,
}));

const mockUseAllFormulas = vi.fn();
const mockUsePreviewFormula = vi.fn();

vi.mock("@/features/formulas/hooks", () => ({
  useAllFormulas: () => mockUseAllFormulas(),
  usePreviewFormula: () => mockUsePreviewFormula(),
}));

describe("PreviewTab", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseAllFormulas.mockReturnValue({ data: [], isLoading: false });
    mockUsePreviewFormula.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      isError: false,
      data: undefined,
    });
  });

  it("renders formula selector", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <PreviewTab />
      </I18nextProvider>
    );
    expect(screen.getByText(/select formula/i)).toBeInTheDocument();
  });

  it("shows error alert when preview mutation fails", () => {
    mockUsePreviewFormula.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      isError: true,
      data: undefined,
    });
    render(
      <I18nextProvider i18n={testI18n}>
        <PreviewTab />
      </I18nextProvider>
    );
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/evaluation failed/i);
  });
});
