import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { toast } from "sonner";
import POIsTab from "./POIsTab";
import { I18nextProvider } from "react-i18next";
import { Toaster } from "sonner";
import { testI18n } from "@/test/test-utils";

const mockUsePOIs = vi.fn();
const mockUpdateStatus = { mutate: vi.fn(), isPending: false };
const mockInterpret = { mutate: vi.fn(), isPending: false };
const mockDeletePOI = { mutate: vi.fn(), isPending: false };

vi.mock("../api", () => ({
  usePOIs: (...args: unknown[]) => mockUsePOIs(...args),
  usePOI: () => ({ data: null, isLoading: false }),
  useUpdatePOIStatus: () => mockUpdateStatus,
  useInterpretPOI: () => mockInterpret,
  useDeletePOI: () => mockDeletePOI,
}));

const samplePOIs = [
  {
    id: "p1", source_id: "s1", rule_id: "r1", rule_name: "High PM",
    status: "new", score: 90, ra: 10.5, dec: 20.3,
    source_data: {}, anomalies: [], created_at: "2026-01-01T00:00:00Z",
    external_matches: [],
  },
  {
    id: "p2", source_id: "s2", rule_id: "r2", rule_name: "Color Excess",
    status: "reviewed", score: 45, ra: 50.1, dec: -10.2,
    source_data: {}, anomalies: [], created_at: "2026-01-02T00:00:00Z",
    external_matches: [],
  },
];

describe("POIsTab", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUsePOIs.mockReturnValue({
      data: { total: 2, pois: samplePOIs },
      isLoading: false,
    });
  });

  it("renders status filter and min score input", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <POIsTab />
      </I18nextProvider>
    );
    expect(screen.getByLabelText(/filter status/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/min score/i)).toBeInTheDocument();
  });

  it("renders POI cards with score and rule name", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <POIsTab />
      </I18nextProvider>
    );
    expect(screen.getByText(/90/)).toBeInTheDocument();
    expect(screen.getByText(/High PM/)).toBeInTheDocument();
    expect(screen.getByText(/Color Excess/)).toBeInTheDocument();
  });

  it("displays total count", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <POIsTab />
      </I18nextProvider>
    );
    expect(screen.getByText(/2 POIs/i)).toBeInTheDocument();
  });

  it("shows empty state when no POIs", () => {
    mockUsePOIs.mockReturnValue({ data: { total: 0, pois: [] }, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIsTab />
      </I18nextProvider>
    );
    expect(screen.getByText(/no points of interest/i)).toBeInTheDocument();
  });

  it("shows error alert when interpret returns success:false (regression ISSUE-77)", async () => {
    mockInterpret.mutate = vi.fn((_poiId, opts) => {
      opts?.onSuccess?.({ success: false, error: "LLM unavailable" });
    });
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <POIsTab />
      </I18nextProvider>
    );
    const interpretBtn = screen.getAllByRole("button", { name: /interpret/i })[0]!;
    await user.click(interpretBtn);
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("filters by status", async () => {
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <POIsTab />
      </I18nextProvider>
    );
    await user.selectOptions(screen.getByLabelText(/filter status/i), "reviewed");
    await user.click(screen.getByRole("button", { name: /apply/i }));
    expect(mockUsePOIs).toHaveBeenCalledWith(
      expect.objectContaining({ status: "reviewed" }),
    );
  });

  it("shows toast on status update failure", async () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockUpdateStatus.mutate = vi.fn((_payload: unknown, opts?: { onError?: (e: Error) => void }) => {
      opts?.onError?.(new Error("Server Error"));
    });
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <Toaster />
        <POIsTab />
      </I18nextProvider>
    );
    // Target the POI card status select (not the filter dropdown)
    const poiStatusSelects = screen.getAllByLabelText(/^Status$/i);
    await user.selectOptions(poiStatusSelects[0]!, "reviewed");
    expect(toastSpy).toHaveBeenCalledWith("Status update failed");
    toastSpy.mockRestore();
  });
});
