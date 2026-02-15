import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import FormulaPreview from "./FormulaPreview";

vi.mock("@/api/client", () => ({
  apiClient: {
    post: vi.fn(),
  },
}));

describe("FormulaPreview", () => {
  it("renders result label", () => {
    render(<FormulaPreview result={42.5} />);
    expect(screen.getByText("Result")).toBeInTheDocument();
  });

  it("displays numeric result", () => {
    render(<FormulaPreview result={42.5} />);
    expect(screen.getByText("42.5")).toBeInTheDocument();
  });

  it("displays loading state", () => {
    render(<FormulaPreview result={null} isLoading />);
    expect(screen.getByText("...")).toBeInTheDocument();
  });

  it("displays error message", () => {
    render(<FormulaPreview result={null} error="Evaluation error" />);
    expect(screen.getByText("Evaluation error")).toBeInTheDocument();
  });

  it("displays expression when provided", () => {
    render(<FormulaPreview result={42} expression="g + c0 + c1*x" />);
    expect(screen.getByText("g + c0 + c1*x")).toBeInTheDocument();
  });
});
