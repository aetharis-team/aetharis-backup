import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import HRDiagram from "./HRDiagram";
import type { HRDataPoint, HRReferenceData } from "../types";

function createWrapper() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <I18nextProvider i18n={testI18n}>
        <QueryClientProvider client={qc}>{children}</QueryClientProvider>
      </I18nextProvider>
    );
  };
}

const referenceData: HRReferenceData = {
  grid: [[0.5, 0.2], [0.1, 0.8]],
  xRange: [-0.5, 2.0],
  yRange: [-2, 14],
};

const queryPoints: HRDataPoint[] = [
  { bp_rp: 0.5, abs_mag: 4.8, source_id: "star1" },
  { bp_rp: 1.2, abs_mag: 1.5, source_id: "star2" },
];

describe("HRDiagram", () => {
  it("renders SVG container with capture target id", () => {
    const { container } = render(
      <HRDiagram queryPoints={queryPoints} referenceData={referenceData} />,
      { wrapper: createWrapper() },
    );
    expect(container.querySelector("#hr-diagram-capture-target")).toBeInTheDocument();
    expect(container.querySelector("svg")).toBeInTheDocument();
  });

  it("renders query points as circles", () => {
    const { container } = render(
      <HRDiagram queryPoints={queryPoints} referenceData={referenceData} />,
      { wrapper: createWrapper() },
    );
    const circles = container.querySelectorAll("circle");
    expect(circles.length).toBe(queryPoints.length);
  });

  it("renders annotations", () => {
    render(
      <HRDiagram queryPoints={queryPoints} referenceData={referenceData} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByText(/main sequence/i)).toBeInTheDocument();
    expect(screen.getByText(/red giants/i)).toBeInTheDocument();
    expect(screen.getByText(/white dwarfs/i)).toBeInTheDocument();
  });

  it("calls onPointClick when circle is clicked", () => {
    const onClick = vi.fn();
    const { container } = render(
      <HRDiagram queryPoints={queryPoints} referenceData={referenceData} onPointClick={onClick} />,
      { wrapper: createWrapper() },
    );
    const circles = container.querySelectorAll("circle");
    fireEvent.click(circles[0]!);
    expect(onClick).toHaveBeenCalledWith("star1");
  });

  it("renders reset zoom button", () => {
    render(
      <HRDiagram queryPoints={queryPoints} referenceData={referenceData} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByText(/reset zoom/i)).toBeInTheDocument();
  });
});
