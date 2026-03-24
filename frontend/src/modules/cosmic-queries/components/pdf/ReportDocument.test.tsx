import { describe, it, expect, vi } from "vitest";

// Mock @react-pdf/renderer before importing the component
vi.mock("@react-pdf/renderer", () => ({
  Document: ({ children }: { children: React.ReactNode }) => <div data-testid="pdf-document">{children}</div>,
  Page: ({ children }: { children: React.ReactNode }) => <div data-testid="pdf-page">{children}</div>,
  View: ({ children }: { children?: React.ReactNode }) => <div>{children}</div>,
  Text: ({ children }: { children?: React.ReactNode }) => <span>{children}</span>,
  Image: ({ src }: { src: string }) => <img src={src} alt="" />,
  StyleSheet: { create: (s: Record<string, unknown>) => s },
}));

import { render, screen } from "@testing-library/react";
import ReportDocument from "./ReportDocument";

describe("ReportDocument", () => {
  const dataPageLabels = {
    title: "AETHARIS",
    subtitle: "Cosmic Queries Report",
    queryParameters: "Query Parameters",
    catalog: "Catalog:",
    target: "Target:",
    ra: "RA:",
    dec: "Dec:",
    radius: "Radius:",
    results: "Results:",
    skyView: "Sky View",
    resultsShowing: "Results (showing 1 of 1)",
  };

  const analysisPageLabels = {
    hrDiagram: "HR Diagram",
    anomalyAnalysis: "Anomaly Analysis",
    totalSources: "Total Sources",
    withAnomalies: "With Anomalies",
    anomalyRate: "Anomaly Rate",
    byType: "By type:",
    source: "Source:",
    score: "Score:",
    footer: "Aetharis v1.0.0",
  };

  const minimalProps = {
    queryResults: [
      { source_id: "star1", ra: 10.5, dec: 41.2, phot_g_mean_mag: 12.0, bp_rp: 0.8, parallax: 5 },
    ],
    anomalyResult: null,
    skyViewImage: null,
    hrDiagramImage: null,
    metadata: {
      resultCount: 1,
      date: "2026-03-14",
    },
    dataPageLabels,
    analysisPageLabels,
  };

  it("renders without crash with minimal data", () => {
    const { container } = render(<ReportDocument {...minimalProps} />);
    expect(container.querySelector("[data-testid='pdf-document']")).toBeInTheDocument();
  });

  it("includes metadata section", () => {
    render(<ReportDocument {...minimalProps} />);
    expect(screen.getByText("AETHARIS")).toBeInTheDocument();
    expect(screen.getByText("2026-03-14")).toBeInTheDocument();
  });

  it("includes table rows from query results", () => {
    render(<ReportDocument {...minimalProps} />);
    expect(screen.getByText("star1")).toBeInTheDocument();
  });

  it("renders anomaly section when present", () => {
    const propsWithAnomalies = {
      ...minimalProps,
      anomalyResult: {
        success: true,
        total_sources: 100,
        sources_with_anomalies: 5,
        total_anomalies: 8,
        anomaly_rate: 5.0,
        by_type: { photometric: 3, color: 5 },
        by_severity: { high: 2, medium: 6 },
        top_anomalies: [{ source_id: "s1", score: 42 }],
        source_anomalies: {},
      },
    };
    render(<ReportDocument {...propsWithAnomalies} />);
    expect(screen.getByText("5.0%")).toBeInTheDocument();
    expect(screen.getByText("Anomaly Rate")).toBeInTheDocument();
  });

  it("renders sky view image when provided", () => {
    const propsWithImage = {
      ...minimalProps,
      skyViewImage: "data:image/png;base64,abc123",
    };
    render(<ReportDocument {...propsWithImage} />);
    expect(screen.getByText("Sky View")).toBeInTheDocument();
  });

  it("renders all metadata fields when provided", () => {
    const fullMetadata = {
      ...minimalProps,
      dataPageLabels: { ...dataPageLabels, resultsShowing: "Results (showing 42 of 42)" },
      metadata: {
        catalog: "gaia",
        target: "M31",
        ra: 10.6847,
        dec: 41.2687,
        radius: 0.5,
        resultCount: 42,
        date: "2026-03-16",
        user: "test@example.com",
      },
    };
    render(<ReportDocument {...fullMetadata} />);
    expect(screen.getByText("gaia")).toBeInTheDocument();
    expect(screen.getByText("M31")).toBeInTheDocument();
    expect(screen.getByText("10.6847")).toBeInTheDocument();
    expect(screen.getByText("41.2687")).toBeInTheDocument();
    expect(screen.getByText("0.5 deg")).toBeInTheDocument();
    expect(screen.getByText("test@example.com")).toBeInTheDocument();
  });

  it("renders HR diagram when provided", () => {
    const propsWithHR = {
      ...minimalProps,
      hrDiagramImage: "data:image/png;base64,hr123",
    };
    render(<ReportDocument {...propsWithHR} />);
    expect(screen.getByText("HR Diagram")).toBeInTheDocument();
  });
});
