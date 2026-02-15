import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import FormulaDisplay from "./FormulaDisplay";

vi.mock("react-katex", () => ({
  InlineMath: ({ math }: { math: string }) => (
    <span data-testid="katex-inline">{math}</span>
  ),
  BlockMath: ({ math }: { math: string }) => (
    <div data-testid="katex-block">{math}</div>
  ),
}));

describe("FormulaDisplay", () => {
  it("renders LaTeX as block math by default", () => {
    render(<FormulaDisplay latex="E = mc^2" />);
    expect(screen.getByTestId("katex-block")).toHaveTextContent("E = mc^2");
  });

  it("renders LaTeX as inline math when inline prop is set", () => {
    render(<FormulaDisplay latex="E = mc^2" inline />);
    expect(screen.getByTestId("katex-inline")).toHaveTextContent("E = mc^2");
  });

  it("applies custom className", () => {
    render(<FormulaDisplay latex="x^2" className="mt-4" data-testid="wrapper" />);
    expect(screen.getByTestId("wrapper").className).toContain("mt-4");
  });

  it("passes additional HTML attributes", () => {
    render(<FormulaDisplay latex="x" data-testid="formula" />);
    expect(screen.getByTestId("formula")).toBeInTheDocument();
  });
});
