import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ScanTab from "./ScanTab";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

const mockScanMutation = {
  mutate: vi.fn(),
  isPending: false,
  isSuccess: false,
  data: undefined as unknown,
};

vi.mock("../hooks", () => ({
  useScan: () => mockScanMutation,
}));

describe("ScanTab", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockScanMutation.mutate = vi.fn();
    mockScanMutation.isPending = false;
    mockScanMutation.isSuccess = false;
    mockScanMutation.data = undefined;
  });

  it("renders ScanForm", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ScanTab />
      </I18nextProvider>
    );
    expect(screen.getByLabelText("Target")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /scan/i })).toBeInTheDocument();
  });

  it("calls useScan mutation on form submit", async () => {
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <ScanTab />
      </I18nextProvider>
    );
    await user.type(screen.getByLabelText("Target"), "M31");
    await user.click(screen.getByRole("button", { name: /scan/i }));
    expect(mockScanMutation.mutate).toHaveBeenCalledWith(
      expect.objectContaining({ target: "M31" }),
    );
  });

  it("shows loading spinner during scan", () => {
    mockScanMutation.isPending = true;
    render(
      <I18nextProvider i18n={testI18n}>
        <ScanTab />
      </I18nextProvider>
    );
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("displays scan results summary", () => {
    mockScanMutation.isSuccess = true;
    mockScanMutation.data = {
      success: true,
      sources_scanned: 500,
      anomalies_found: 12,
      pois_found: 3,
      pois: [],
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <ScanTab />
      </I18nextProvider>
    );
    expect(screen.getByText(/500/)).toBeInTheDocument();
    expect(screen.getByText(/12/)).toBeInTheDocument();
    expect(screen.getByText(/3/)).toBeInTheDocument();
  });

  it("shows error message when scan fails (regression ISSUE-69)", () => {
    Object.assign(mockScanMutation, { isError: true, error: new Error("Service unavailable") });
    render(
      <I18nextProvider i18n={testI18n}>
        <ScanTab />
      </I18nextProvider>
    );
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("lists POIs found in results", () => {
    mockScanMutation.isSuccess = true;
    mockScanMutation.data = {
      success: true,
      sources_scanned: 100,
      anomalies_found: 2,
      pois_found: 1,
      pois: [
        {
          id: "p1",
          source_id: "src1",
          rule_id: "r1",
          rule_name: "High PM",
          status: "new",
          score: 85.5,
          ra: 83.63,
          dec: 22.01,
          source_data: {},
          anomalies: [],
          created_at: "2026-01-01T00:00:00Z",
          external_matches: [],
        },
      ],
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <ScanTab />
      </I18nextProvider>
    );
    expect(screen.getByText(/85\.5/)).toBeInTheDocument();
    expect(screen.getByText(/High PM/)).toBeInTheDocument();
  });
});
