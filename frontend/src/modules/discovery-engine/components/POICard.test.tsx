import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import POICard from "./POICard";
import type { POIResponse } from "@/api/types";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

const basePOI: POIResponse = {
  id: "p1",
  source_id: "src1",
  rule_id: "r1",
  rule_name: "High Proper Motion",
  status: "new",
  score: 85.5,
  ra: 83.6331,
  dec: 22.0145,
  source_data: {},
  anomalies: [],
  created_at: "2026-01-01T00:00:00Z",
  external_matches: [],
};

describe("POICard", () => {
  it("renders score, rule_name, status badge, and coordinates", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <POICard poi={basePOI} onStatusChange={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText(/85\.5/)).toBeInTheDocument();
    expect(screen.getByText(/High Proper Motion/)).toBeInTheDocument();
    expect(screen.getAllByText("New").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/83\.6331/)).toBeInTheDocument();
  });

  it("shows external matches count when present", () => {
    const poi = {
      ...basePOI,
      external_matches: [
        { external_id: "e1", source: "SIMBAD", name: "HD 12345", separation_arcsec: 1.2, confidence: 0.95 },
      ],
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <POICard poi={poi} onStatusChange={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText(/1 match/i)).toBeInTheDocument();
  });

  it("renders Interpret button and calls onInterpret", async () => {
    const onInterpret = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <POICard poi={basePOI} onStatusChange={vi.fn()} onInterpret={onInterpret} />
      </I18nextProvider>
    );
    await user.click(screen.getByRole("button", { name: /interpret/i }));
    expect(onInterpret).toHaveBeenCalledWith("p1");
  });

  it("displays interpretation when available", () => {
    const poi = { ...basePOI, interpretation: "This source shows unusual proper motion." };
    render(
      <I18nextProvider i18n={testI18n}>
        <POICard poi={poi} onStatusChange={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText(/unusual proper motion/)).toBeInTheDocument();
  });

  it("renders status select and calls onStatusChange", async () => {
    const onStatusChange = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <POICard poi={basePOI} onStatusChange={onStatusChange} onInterpret={vi.fn()} />
      </I18nextProvider>
    );
    await user.selectOptions(screen.getByLabelText(/status/i), "reviewed");
    expect(onStatusChange).toHaveBeenCalledWith("p1", "reviewed");
  });
});
