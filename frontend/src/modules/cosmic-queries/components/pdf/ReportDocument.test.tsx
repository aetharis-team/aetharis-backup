import { describe, it, expect, vi } from "vitest";

// Mock @react-pdf/renderer before importing the component
vi.mock("@react-pdf/renderer", () => ({
  Document: ({ children }: { children: React.ReactNode }) => <div data-testid="pdf-document">{children}</div>,
  Page: ({ children }: { children: React.ReactNode }) => <div data-testid="pdf-page">{children}</div>,
  View: ({ children, style }: { children?: React.ReactNode; style?: unknown }) => <div>{children}</div>,
  Text: ({ children }: { children?: React.ReactNode }) => <span>{children}</span>,
  Image: ({ src }: { src: string }) => <img src={src} alt="" />,
  StyleSheet: { create: (s: Record<string, unknown>) => s },
}));

import { render, screen } from "@testing-library/react";
import ReportDocument from "./ReportDocument";

describe("ReportDocument", () => {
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
});
