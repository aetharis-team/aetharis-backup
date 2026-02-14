import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import Card from "./Card";

describe("Card", () => {
  it("renders children", () => {
    render(<Card>Card content</Card>);
    expect(screen.getByText("Card content")).toBeInTheDocument();
  });

  it("applies obsidian background", () => {
    render(<Card data-testid="card">Content</Card>);
    expect(screen.getByTestId("card").className).toContain("bg-obsidian");
  });

  it("applies spectralColor as left border", () => {
    render(<Card spectralColor="#e3a547" data-testid="card">Content</Card>);
    const card = screen.getByTestId("card");
    expect(card.style.borderLeftColor).toBe("rgb(227, 165, 71)");
    expect(card.style.borderLeftWidth).toBe("3px");
  });

  it("applies hover scale when hoverable", () => {
    render(<Card hoverable data-testid="card">Content</Card>);
    expect(screen.getByTestId("card").className).toContain("hover:scale-[1.01]");
  });
});
