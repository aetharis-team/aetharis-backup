import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import RiskScoreDisplay from "./RiskScoreDisplay";

describe("RiskScoreDisplay", () => {
  it("renders overall score and risk level badge", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RiskScoreDisplay
          overallScore={42.5}
          riskLevel="Medium"
          successProbability={85.0}
          collisionProbability={0.0003}
        />
      </I18nextProvider>
    );
    expect(screen.getByText("42.5")).toBeInTheDocument();
    expect(screen.getByText("Medium")).toBeInTheDocument();
  });

  it("renders success probability", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RiskScoreDisplay
          overallScore={15.0}
          riskLevel="Low"
          successProbability={95.0}
          collisionProbability={0.0001}
        />
      </I18nextProvider>
    );
    expect(screen.getByText("95.0%")).toBeInTheDocument();
    expect(screen.getByText("Success Probability")).toBeInTheDocument();
  });

  it("renders collision probability in scientific notation", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RiskScoreDisplay
          overallScore={80.0}
          riskLevel="Critical"
          successProbability={50.0}
          collisionProbability={0.0042}
        />
      </I18nextProvider>
    );
    expect(screen.getByText("4.20e-3")).toBeInTheDocument();
    expect(screen.getByText("Critical")).toBeInTheDocument();
  });
});
