import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import FormulaPreview from "./FormulaPreview";

vi.mock("@/api/client", () => ({
  apiClient: {
    post: vi.fn(),
  },
}));

function wrap(ui: React.ReactElement) {
  return render(<I18nextProvider i18n={testI18n}>{ui}</I18nextProvider>);
}

describe("FormulaPreview", () => {
  it("renders result label", () => {
    wrap(<FormulaPreview result={42.5} />);
    expect(screen.getByText("Result")).toBeInTheDocument();
  });

  it("displays numeric result", () => {
    wrap(<FormulaPreview result={42.5} />);
    expect(screen.getByText("42.5")).toBeInTheDocument();
  });

  it("displays loading state", () => {
    wrap(<FormulaPreview result={null} isLoading />);
    expect(screen.getByText("...")).toBeInTheDocument();
  });

  it("displays error message", () => {
    wrap(<FormulaPreview result={null} error="Evaluation error" />);
    expect(screen.getByText("Evaluation error")).toBeInTheDocument();
  });

  it("displays expression when provided", () => {
    wrap(<FormulaPreview result={42} expression="g + c0 + c1*x" />);
    expect(screen.getByText("g + c0 + c1*x")).toBeInTheDocument();
  });
});
