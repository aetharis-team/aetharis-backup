import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import RiskScoreDisplay from "./RiskScoreDisplay";

describe("RiskScoreDisplay", () => {
  it("renders overall score and risk level badge", () => {
    render(
      <RiskScoreDisplay
        overallScore={42.5}
        riskLevel="Medium"
        successProbability={0.85}
        collisionProbability={0.0003}
      />,
    );
    expect(screen.getByText("42.5")).toBeInTheDocument();
    expect(screen.getByText("Medium")).toBeInTheDocument();
  });

  it("renders success probability", () => {
    render(
      <RiskScoreDisplay
        overallScore={15.0}
        riskLevel="Low"
        successProbability={0.95}
        collisionProbability={0.0001}
      />,
    );
    expect(screen.getByText("95.0%")).toBeInTheDocument();
    expect(screen.getByText("Success Probability")).toBeInTheDocument();
  });

  it("renders collision probability in scientific notation", () => {
    render(
      <RiskScoreDisplay
        overallScore={80.0}
        riskLevel="Critical"
        successProbability={0.5}
        collisionProbability={0.0042}
      />,
    );
    expect(screen.getByText("4.20e-3")).toBeInTheDocument();
    expect(screen.getByText("Critical")).toBeInTheDocument();
  });
});
