import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import RiskFactorsCard from "./RiskFactorsCard";
import type { RiskFactors } from "@/api/types";

const mockFactors: RiskFactors = {
  debris_density: 12.5,
  collision_probability: 18.0,
  conjunction_events: 8.0,
  orbital_congestion: 6.5,
  temporal: 4.0,
  total: 49.0,
};

describe("RiskFactorsCard", () => {
  it("renders all 5 factor labels", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RiskFactorsCard factors={mockFactors} />
      </I18nextProvider>
    );
    expect(screen.getByText("Debris Density")).toBeInTheDocument();
    expect(screen.getByText("Collision Probability")).toBeInTheDocument();
    expect(screen.getByText("Conjunction Events")).toBeInTheDocument();
    expect(screen.getByText("Orbital Congestion")).toBeInTheDocument();
    expect(screen.getByText("Temporal")).toBeInTheDocument();
  });

  it("renders progress bars for each factor", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RiskFactorsCard factors={mockFactors} />
      </I18nextProvider>
    );
    const bars = screen.getAllByRole("progressbar");
    expect(bars).toHaveLength(5);
    expect(bars[0]).toHaveAttribute("aria-valuenow", "12.5");
    expect(bars[0]).toHaveAttribute("aria-valuemax", "25");
  });

  it("renders total score", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <RiskFactorsCard factors={mockFactors} />
      </I18nextProvider>
    );
    expect(screen.getByText("Total")).toBeInTheDocument();
    expect(screen.getByText("49.0 / 100")).toBeInTheDocument();
  });
});
