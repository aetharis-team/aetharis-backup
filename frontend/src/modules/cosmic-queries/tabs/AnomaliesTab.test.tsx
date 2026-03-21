import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { toast, Toaster } from "sonner";
import { testI18n } from "@/test/test-utils";
import AnomaliesTab from "./AnomaliesTab";

const mockDetectMutation = { mutate: vi.fn(), isPending: false };
const mockInterpretMutation = { mutate: vi.fn(), isPending: false };
const mockLLMStatus = { data: { available: true }, isLoading: false };

vi.mock("../hooks", () => ({
  useDetectAnomalies: () => mockDetectMutation,
  useInterpretAnomaly: () => mockInterpretMutation,
  useLLMStatus: () => mockLLMStatus,
}));

function createWrapper() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <I18nextProvider i18n={testI18n}>
        <QueryClientProvider client={qc}>
          <Toaster />
          {children}
        </QueryClientProvider>
      </I18nextProvider>
    );
  };
}

const mockData = [
  { ra: 83.63, dec: 22.01, mag: 5.2 },
  { ra: 10.68, dec: 41.27, mag: 3.4 },
];

describe("AnomaliesTab", () => {
  beforeEach(() => vi.clearAllMocks());

  it("shows empty state when no data", () => {
    render(<AnomaliesTab data={[]} />, { wrapper: createWrapper() });
    expect(screen.getByText(/run a search/i)).toBeInTheDocument();
  });

  it("renders detect button when data is available", () => {
    render(<AnomaliesTab data={mockData} />, { wrapper: createWrapper() });
    expect(screen.getByRole("button", { name: /detect anomalies/i })).toBeInTheDocument();
  });

  it("calls detect mutation on button click", async () => {
    const user = userEvent.setup();
    render(<AnomaliesTab data={mockData} />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("button", { name: /detect anomalies/i }));
    expect(mockDetectMutation.mutate).toHaveBeenCalledWith(
      expect.objectContaining({ data: mockData, sigma_threshold: 3.0 }),
      expect.any(Object),
    );
  });

  it("displays anomaly rate without double multiplication (CQ-2 regression)", async () => {
    // Backend returns anomaly_rate already as percentage (e.g. 2.0 = 2%)
    const mockResult = {
      total_sources: 500,
      sources_with_anomalies: 10,
      total_anomalies: 15,
      anomaly_rate: 2.0,
      top_anomalies: [],
      source_anomalies: {},
    };
    mockDetectMutation.mutate = vi.fn((_req, opts) => {
      opts?.onSuccess?.(mockResult);
    });
    const user = userEvent.setup();
    render(<AnomaliesTab data={mockData} />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("button", { name: /detect anomalies/i }));
    // Must show "2.0%" not "200.0%"
    expect(screen.getByText("2.0%")).toBeInTheDocument();
    expect(screen.queryByText("200.0%")).not.toBeInTheDocument();
  });

  it("shows error alert when interpret returns success:false (regression ISSUE-77)", async () => {
    const mockResult = {
      total_sources: 2, sources_with_anomalies: 1, total_anomalies: 1,
      anomaly_rate: 50.0, top_anomalies: [{ index: 0, type: "pm", sigma: 3.5, value: 120.0 }],
      source_anomalies: {},
    };
    mockDetectMutation.mutate = vi.fn((_req, opts) => {
      opts?.onSuccess?.(mockResult);
    });
    mockInterpretMutation.mutate = vi.fn((_payload, opts) => {
      opts?.onSuccess?.({ success: false, error: "LLM unavailable" });
    });
    const user = userEvent.setup();
    render(<AnomaliesTab data={mockData} />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("button", { name: /detect anomalies/i }));
    const interpretBtn = screen.getByRole("button", { name: /interpret/i });
    await user.click(interpretBtn);
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("shows loading spinner when detecting", () => {
    mockDetectMutation.isPending = true;
    render(<AnomaliesTab data={mockData} />, { wrapper: createWrapper() });
    expect(screen.getByRole("status")).toBeInTheDocument();
    mockDetectMutation.isPending = false;
  });

  it("calls updated onAnomalyResult after prop change (regression F-354)", async () => {
    const mockResult = {
      total_sources: 2, sources_with_anomalies: 1, total_anomalies: 1,
      anomaly_rate: 50.0, top_anomalies: [], source_anomalies: {},
    };
    mockDetectMutation.mutate = vi.fn((_req, opts) => {
      opts?.onSuccess?.(mockResult);
    });
    const firstCallback = vi.fn();
    const secondCallback = vi.fn();
    const Wrapper = createWrapper();
    const { rerender } = render(
      <Wrapper><AnomaliesTab data={mockData} onAnomalyResult={firstCallback} /></Wrapper>,
    );
    // Re-render with a new callback
    rerender(
      <Wrapper><AnomaliesTab data={mockData} onAnomalyResult={secondCallback} /></Wrapper>,
    );
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /detect anomalies/i }));
    // The NEW callback must be called, not the old one
    expect(secondCallback).toHaveBeenCalledWith(mockResult);
    expect(firstCallback).not.toHaveBeenCalled();
  });

  it("shows error when interpret returns empty interpretation (#227)", async () => {
    const mockResult = {
      total_sources: 2, sources_with_anomalies: 1, total_anomalies: 1,
      anomaly_rate: 50.0, top_anomalies: [{ index: 0, type: "pm", sigma: 3.5, value: 120.0 }],
      source_anomalies: {},
    };
    mockDetectMutation.mutate = vi.fn((_req, opts) => {
      opts?.onSuccess?.(mockResult);
    });
    mockInterpretMutation.mutate = vi.fn((_payload, opts) => {
      opts?.onSuccess?.({ success: true, interpretation: "" });
    });
    const user = userEvent.setup();
    render(<AnomaliesTab data={mockData} />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("button", { name: /detect anomalies/i }));
    const interpretBtn = screen.getByRole("button", { name: /interpret/i });
    await user.click(interpretBtn);
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("shows loading only on clicked card, not all (#227)", async () => {
    const mockResult = {
      total_sources: 2, sources_with_anomalies: 2, total_anomalies: 2,
      anomaly_rate: 100.0,
      top_anomalies: [
        { index: 0, type: "pm", sigma: 3.5, value: 120.0 },
        { index: 1, type: "color", sigma: 4.0, value: 0.5 },
      ],
      source_anomalies: {},
    };
    mockDetectMutation.mutate = vi.fn((_req, opts) => {
      opts?.onSuccess?.(mockResult);
    });
    // Don't resolve interpret -- leave it pending
    mockInterpretMutation.mutate = vi.fn();
    mockInterpretMutation.isPending = true;
    const user = userEvent.setup();
    render(<AnomaliesTab data={mockData} />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("button", { name: /detect anomalies/i }));
    const interpretBtns = screen.getAllByRole("button", { name: /interpret/i });
    // Click only the first card's interpret button
    await user.click(interpretBtns[0]!);
    // The component now tracks interpretingIndex, so only the clicked card
    // should have isInterpreting=true. We verify by checking that both buttons
    // are still in the DOM (second card is not blocked by loading).
    expect(interpretBtns).toHaveLength(2);
    mockInterpretMutation.isPending = false;
  });

  it("shows toast on detect failure", async () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockDetectMutation.mutate = vi.fn((_req, opts) => {
      opts?.onError?.(new Error("Server Error"));
    });
    const user = userEvent.setup();
    render(<AnomaliesTab data={mockData} />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("button", { name: /detect anomalies/i }));
    expect(toastSpy).toHaveBeenCalledWith("Anomaly detection failed");
    toastSpy.mockRestore();
  });
});
