import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import QueryErrorAlert from "./QueryErrorAlert";

describe("QueryErrorAlert", () => {
  it("renders children", () => {
    render(<QueryErrorAlert>Something went wrong</QueryErrorAlert>);
    expect(screen.getByText("Something went wrong")).toBeInTheDocument();
  });

  it("has role alert for accessibility", () => {
    render(<QueryErrorAlert>Error</QueryErrorAlert>);
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("applies base alert classes", () => {
    render(<QueryErrorAlert>Error</QueryErrorAlert>);
    const el = screen.getByRole("alert");
    expect(el.className).toContain("border-alert/30");
    expect(el.className).toContain("bg-alert/5");
    expect(el.className).toContain("text-alert");
  });

  it("accepts additional className", () => {
    render(<QueryErrorAlert className="mt-4">Error</QueryErrorAlert>);
    const el = screen.getByRole("alert");
    expect(el.className).toContain("mt-4");
    expect(el.className).toContain("text-alert");
  });
});
