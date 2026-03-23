import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { toast, Toaster } from "sonner";
import { testI18n } from "@/test/test-utils";
import HistoryTab from "./HistoryTab";

const mockHistoryData = {
  items: [
    {
      id: "a1",
      launch_site: "Kourou (CSG)",
      target_orbit: "LEO (400km)",
      risk_level: "Low",
      overall_score: 82.5,
      created_at: "2026-03-10T12:00:00Z",
    },
  ],
  total: 1,
};

const mockDeleteMutate = vi.fn();
const mockUseAssessmentHistory = vi.fn();

vi.mock("../hooks", () => ({
  useAssessmentHistory: () => mockUseAssessmentHistory(),
  useDeleteAssessment: () => ({
    mutate: mockDeleteMutate,
    isPending: false,
  }),
}));

function renderTab(onLoad = vi.fn()) {
  return render(
    <I18nextProvider i18n={testI18n}>
      <Toaster />
      <HistoryTab onLoad={onLoad} />
    </I18nextProvider>,
  );
}

describe("HistoryTab", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseAssessmentHistory.mockReturnValue({
      data: mockHistoryData,
      isLoading: false,
    });
  });

  it("renders history items", () => {
    renderTab();
    expect(screen.getByText("Kourou (CSG)")).toBeInTheDocument();
    expect(screen.getByText("LEO (400km)")).toBeInTheDocument();
  });

  it("shows toast on delete failure", async () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockDeleteMutate.mockImplementation((_id: string, opts?: { onError?: (e: Error) => void }) => {
      opts?.onError?.(new Error("Server Error"));
    });
    const user = userEvent.setup();
    renderTab();
    await user.click(screen.getByRole("button", { name: /delete/i }));
    expect(toastSpy).toHaveBeenCalledWith("Could not delete assessment");
    toastSpy.mockRestore();
  });

  it("shows error alert and toast when history query fails", () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockUseAssessmentHistory.mockReturnValue({ data: undefined, isLoading: false, isError: true });
    renderTab();
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Failed to load assessment history");
    expect(toastSpy).toHaveBeenCalledWith("Failed to load assessment history");
    toastSpy.mockRestore();
  });
});
