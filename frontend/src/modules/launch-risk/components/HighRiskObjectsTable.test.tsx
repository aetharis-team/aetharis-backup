import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import HighRiskObjectsTable from "./HighRiskObjectsTable";
import type { HighRiskObject } from "@/api/types";

const mockObjects: HighRiskObject[] = [
  { norad_id: 25544, name: "ISS (ZARYA)", distance_km: 12.3, risk_level: "moderate", object_type: "PAYLOAD" },
  { norad_id: 40000, name: "COSMOS DEB", distance_km: 5.1, risk_level: "critical", object_type: "DEBRIS" },
  { norad_id: 35000, name: "SL-16 R/B", distance_km: 8.7, risk_level: "high", object_type: "ROCKET BODY" },
];

describe("HighRiskObjectsTable", () => {
  it("renders table with correct columns", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <HighRiskObjectsTable objects={mockObjects} />
      </I18nextProvider>
    );
    expect(screen.getByText("NORAD ID")).toBeInTheDocument();
    expect(screen.getByText("Name")).toBeInTheDocument();
    expect(screen.getByText("Distance (km)")).toBeInTheDocument();
    expect(screen.getByText("Risk Level")).toBeInTheDocument();
    expect(screen.getByText("Type")).toBeInTheDocument();
    expect(screen.getByText("ISS (ZARYA)")).toBeInTheDocument();
    expect(screen.getByText("critical")).toBeInTheDocument();
  });

  it("renders risk level badges", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <HighRiskObjectsTable objects={mockObjects} />
      </I18nextProvider>
    );
    expect(screen.getByText("critical")).toBeInTheDocument();
    expect(screen.getByText("high")).toBeInTheDocument();
    expect(screen.getByText("moderate")).toBeInTheDocument();
  });

  it("renders empty state when no objects", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <HighRiskObjectsTable objects={[]} />
      </I18nextProvider>
    );
    expect(screen.getByText("No high-risk objects detected")).toBeInTheDocument();
  });
});
