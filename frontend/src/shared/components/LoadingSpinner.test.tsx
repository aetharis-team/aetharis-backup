import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import LoadingSpinner from "./LoadingSpinner";

describe("LoadingSpinner", () => {
  it("renders with status role", () => {
    render(<LoadingSpinner />);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("has Loading aria-label", () => {
    render(<LoadingSpinner />);
    expect(screen.getByLabelText("Loading")).toBeInTheDocument();
  });

  it("applies scan-line animation", () => {
    render(<LoadingSpinner />);
    const inner = screen.getByRole("status").firstElementChild;
    expect(inner?.className).toContain("animate-scan-line");
  });
});
