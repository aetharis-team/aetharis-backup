import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import PipelineTab from "./PipelineTab";

const mockTrigger = vi.fn();
const mockClearCache = vi.fn();

vi.mock("../hooks", () => ({
  useSourceHealth: () => ({
    data: [
      { source: "spacetrack", healthy: true, latency_ms: 42, last_checked: "2026-02-15T00:00:00Z", error: null },
      { source: "celestrak", healthy: true, latency_ms: 30, last_checked: "2026-02-15T00:00:00Z", error: null },
      { source: "vizier", healthy: false, latency_ms: null, last_checked: "2026-02-15T00:00:00Z", error: "timeout" },
    ],
  }),
  usePipelineStatus: () => ({
    data: [
      { job_id: "refresh_tle", name: "Refresh TLE", next_run_time: "2026-02-15T12:00:00Z" },
      { job_id: "refresh_vizier", name: "Refresh VizieR", next_run_time: null },
    ],
  }),
  usePipelineHistory: () => ({
    data: {
      runs: [
        {
          id: "run-1",
          source: "tle",
          status: "success",
          started_at: "2026-02-15T06:00:00Z",
          finished_at: "2026-02-15T06:01:00Z",
          records_fetched: 500,
          error_message: null,
          triggered_by: "scheduler",
        },
      ],
      total: 1,
    },
  }),
  useTriggerPipeline: () => ({ mutate: mockTrigger, isPending: false }),
  useCacheStats: () => ({ data: { hits: 100, misses: 20, sets: 50, key_count: 30 } }),
  useClearCache: () => ({ mutate: mockClearCache, isPending: false }),
}));

function renderTab() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <I18nextProvider i18n={testI18n}>
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <PipelineTab />
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

describe("PipelineTab", () => {
  it("renders health cards for all sources", () => {
    renderTab();
    expect(screen.getByText("spacetrack")).toBeInTheDocument();
    expect(screen.getByText("celestrak")).toBeInTheDocument();
    expect(screen.getByText("vizier")).toBeInTheDocument();
  });

  it("shows healthy/unhealthy badges", () => {
    renderTab();
    const healthyBadges = screen.getAllByText("healthy");
    expect(healthyBadges.length).toBe(2);
    expect(screen.getByText("unhealthy")).toBeInTheDocument();
  });

  it("shows error for unhealthy source", () => {
    renderTab();
    expect(screen.getByText("timeout")).toBeInTheDocument();
  });

  it("renders scheduled jobs", () => {
    renderTab();
    expect(screen.getByText("Refresh TLE")).toBeInTheDocument();
    expect(screen.getByText("Refresh VizieR")).toBeInTheDocument();
  });

  it("renders trigger buttons", () => {
    renderTab();
    const triggerButtons = screen.getAllByText("Trigger");
    expect(triggerButtons.length).toBe(2);
  });

  it("calls trigger on button click", async () => {
    const user = userEvent.setup();
    renderTab();
    const triggerButtons = screen.getAllByText("Trigger");
    await user.click(triggerButtons[0]!);
    expect(mockTrigger).toHaveBeenCalledWith("refresh_tle");
  });

  it("renders pipeline history", () => {
    renderTab();
    expect(screen.getByText("scheduler")).toBeInTheDocument();
    expect(screen.getByText("500")).toBeInTheDocument();
  });

  it("shows cache stats", () => {
    renderTab();
    expect(screen.getByText("Hits: 100")).toBeInTheDocument();
    expect(screen.getByText("Misses: 20")).toBeInTheDocument();
  });

  it("renders source filter for history", () => {
    renderTab();
    expect(screen.getByText("All sources")).toBeInTheDocument();
  });

  it("renders clear cache button", () => {
    renderTab();
    expect(screen.getByText("Clear")).toBeInTheDocument();
  });

  it("renders cache source selector", () => {
    renderTab();
    expect(screen.getByText("CelesTrak")).toBeInTheDocument();
  });

  it("calls clearCache mutation on button click", async () => {
    const user = userEvent.setup();
    renderTab();
    const clearButton = screen.getByText("Clear");
    await user.click(clearButton);
    expect(mockClearCache).toHaveBeenCalledWith("celestrak", expect.any(Object));
  });
});
