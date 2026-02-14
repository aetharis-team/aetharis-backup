import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import Badge from "./Badge";

describe("Badge", () => {
  it("renders text content", () => {
    render(<Badge>Active</Badge>);
    expect(screen.getByText("Active")).toBeInTheDocument();
  });

  it("applies info variant by default (signal color)", () => {
    render(<Badge>Info</Badge>);
    expect(screen.getByText("Info").className).toContain("text-signal");
  });

  it("applies success variant (emission color)", () => {
    render(<Badge variant="success">OK</Badge>);
    expect(screen.getByText("OK").className).toContain("text-emission");
  });

  it("applies warning variant (caution color)", () => {
    render(<Badge variant="warning">Warn</Badge>);
    expect(screen.getByText("Warn").className).toContain("text-caution");
  });

  it("applies danger variant (flare color)", () => {
    render(<Badge variant="danger">Error</Badge>);
    expect(screen.getByText("Error").className).toContain("text-flare");
  });

  it("applies sm size", () => {
    render(<Badge size="sm">Small</Badge>);
    expect(screen.getByText("Small").className).toContain("text-xs");
  });

  it("applies md size by default", () => {
    render(<Badge>Medium</Badge>);
    expect(screen.getByText("Medium").className).toContain("text-sm");
  });
});
