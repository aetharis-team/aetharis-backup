import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import AnomalyCard from "./AnomalyCard";

const mockAnomaly = {
  score: 4.56,
  type: "photometric",
  severity: "high",
  source_id: "src-001",
};

describe("AnomalyCard", () => {
  it("renders score, type badge, and severity badge", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <AnomalyCard anomaly={mockAnomaly} onInterpret={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText("4.56")).toBeInTheDocument();
    expect(screen.getByText("Photometric")).toBeInTheDocument();
    expect(screen.getByText("High")).toBeInTheDocument();
  });

  it("disables interpret button when LLM is unavailable", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <AnomalyCard anomaly={mockAnomaly} llmAvailable={false} onInterpret={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByRole("button", { name: /interpret/i })).toBeDisabled();
  });

  it("shows tooltip on interpret button when LLM is unavailable (regression ISSUE-35-A)", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <AnomalyCard anomaly={mockAnomaly} llmAvailable={false} onInterpret={vi.fn()} />
      </I18nextProvider>
    );
    const btn = screen.getByRole("button", { name: /interpret/i });
    expect(btn).toHaveAttribute("title", "AI interpretation not configured");
  });

  it("does not show unavailable tooltip when LLM is available", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <AnomalyCard anomaly={mockAnomaly} llmAvailable={true} onInterpret={vi.fn()} />
      </I18nextProvider>
    );
    const btn = screen.getByRole("button", { name: /interpret/i });
    expect(btn).not.toHaveAttribute("title");
  });

  it("shows interpretation text when available", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <AnomalyCard
          anomaly={mockAnomaly}
          interpretation="This anomaly indicates a variable star."
          onInterpret={vi.fn()}
        />
      </I18nextProvider>
    );
    expect(screen.getByText(/variable star/)).toBeInTheDocument();
  });
});
