import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import StatusBadge from "./StatusBadge";

describe("StatusBadge", () => {
  it("renders the status text", () => {
    render(<StatusBadge status="new" />);
    expect(screen.getByText("new")).toBeInTheDocument();
  });

  it("applies signal color for new status", () => {
    render(<StatusBadge status="new" />);
    expect(screen.getByText("new")).toHaveClass("text-signal");
  });

  it("applies emission color for reviewed status", () => {
    render(<StatusBadge status="reviewed" />);
    expect(screen.getByText("reviewed")).toHaveClass("text-emission");
  });

  it("applies frost color for archived status", () => {
    render(<StatusBadge status="archived" />);
    expect(screen.getByText("archived")).toHaveClass("text-frost");
  });

  it("applies flare color for false_positive status", () => {
    render(<StatusBadge status="false_positive" />);
    expect(screen.getByText("false_positive")).toHaveClass("text-flare");
  });
});
