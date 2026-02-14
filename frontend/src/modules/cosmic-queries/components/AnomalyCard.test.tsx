import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import AnomalyCard from "./AnomalyCard";

const mockAnomaly = {
  score: 4.56,
  type: "photometric",
  severity: "high",
  source_id: "src-001",
};

describe("AnomalyCard", () => {
  it("renders score, type badge, and severity badge", () => {
    render(<AnomalyCard anomaly={mockAnomaly} onInterpret={vi.fn()} />);
    expect(screen.getByText("4.56")).toBeInTheDocument();
    expect(screen.getByText("photometric")).toBeInTheDocument();
    expect(screen.getByText("high")).toBeInTheDocument();
  });

  it("disables interpret button when LLM is unavailable", () => {
    render(<AnomalyCard anomaly={mockAnomaly} llmAvailable={false} onInterpret={vi.fn()} />);
    expect(screen.getByRole("button", { name: /interpret/i })).toBeDisabled();
  });

  it("shows interpretation text when available", () => {
    render(
      <AnomalyCard
        anomaly={mockAnomaly}
        interpretation="This anomaly indicates a variable star."
        onInterpret={vi.fn()}
      />,
    );
    expect(screen.getByText(/variable star/)).toBeInTheDocument();
  });
});
