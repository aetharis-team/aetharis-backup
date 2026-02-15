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
    expect(screen.getByText("photometric")).toBeInTheDocument();
    expect(screen.getByText("high")).toBeInTheDocument();
  });

  it("disables interpret button when LLM is unavailable", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <AnomalyCard anomaly={mockAnomaly} llmAvailable={false} onInterpret={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByRole("button", { name: /interpret/i })).toBeDisabled();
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
