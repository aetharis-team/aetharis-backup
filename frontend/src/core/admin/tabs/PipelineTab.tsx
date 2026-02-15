import { useState } from "react";
import Card from "@/shared/components/Card";
import Badge from "@/shared/components/Badge";
import Button from "@/shared/components/Button";
import Table from "@/shared/components/Table";
import Pagination from "@/shared/components/Pagination";
import Select from "@/shared/components/Select";
import {
  useSourceHealth,
  usePipelineStatus,
  usePipelineHistory,
  useTriggerPipeline,
  useCacheStats,
} from "../api";
import type { Column } from "@/shared/components/Table";
import type { DataSourceHealth, PipelineRun, PipelineJobStatus } from "../types";

const SOURCES = [
  { value: "", label: "All sources" },
  { value: "tle", label: "TLE" },
  { value: "vizier", label: "VizieR" },
];

const PAGE_SIZE = 10;

const STATUS_VARIANTS: Record<string, "default" | "info" | "success" | "warning"> = {
  success: "success",
  running: "info",
  pending: "default",
  failed: "warning",
};

export default function PipelineTab() {
  const { data: healthData } = useSourceHealth();
  const { data: jobsData } = usePipelineStatus();
  const { data: cacheData } = useCacheStats();
  const trigger = useTriggerPipeline();

  const [sourceFilter, setSourceFilter] = useState("");
  const [historyPage, setHistoryPage] = useState(1);

  const { data: historyData } = usePipelineHistory({
    source: sourceFilter || undefined,
    limit: PAGE_SIZE,
    offset: (historyPage - 1) * PAGE_SIZE,
  });

  // -- Health cards -----------------------------------------------------------

  const healthCards = (healthData ?? []).map((src: DataSourceHealth) => (
    <Card key={src.source} className="flex-1">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-text-primary">{src.source}</span>
        <Badge variant={src.healthy ? "success" : "warning"}>
          {src.healthy ? "healthy" : "unhealthy"}
        </Badge>
      </div>
      {src.latency_ms != null && (
        <p className="mt-1 text-xs text-text-tertiary">{src.latency_ms}ms</p>
      )}
      {src.error && (
        <p className="mt-1 text-xs text-flare">{src.error}</p>
      )}
    </Card>
  ));

  // -- Jobs table -------------------------------------------------------------

  const jobColumns: Column<PipelineJobStatus>[] = [
    { key: "name", header: "Job" },
    { key: "job_id", header: "ID" },
    {
      key: "next_run_time",
      header: "Next run",
      render: (j) =>
        j.next_run_time ? new Date(j.next_run_time).toLocaleString() : "N/A",
    },
    {
      key: "actions",
      header: "",
      render: (j) => (
        <Button
          variant="secondary"
          size="sm"
          disabled={trigger.isPending}
          onClick={() => trigger.mutate(j.job_id)}
        >
          Trigger
        </Button>
      ),
    },
  ];

  // -- History table ----------------------------------------------------------

  const historyColumns: Column<PipelineRun>[] = [
    { key: "source", header: "Source" },
    {
      key: "status",
      header: "Status",
      render: (r) => (
        <Badge variant={STATUS_VARIANTS[r.status] ?? "default"}>{r.status}</Badge>
      ),
    },
    {
      key: "started_at",
      header: "Started",
      render: (r) => new Date(r.started_at).toLocaleString(),
    },
    { key: "records_fetched", header: "Records" },
    { key: "triggered_by", header: "Triggered by" },
    {
      key: "error_message",
      header: "Error",
      render: (r) =>
        r.error_message ? (
          <span className="text-flare">{r.error_message}</span>
        ) : (
          <span className="text-text-tertiary">--</span>
        ),
    },
  ];

  const historyTotalPages = Math.max(
    1,
    Math.ceil((historyData?.total ?? 0) / PAGE_SIZE),
  );

  return (
    <div className="space-y-6">
      {/* Health */}
      <section>
        <h3 className="mb-3 text-sm font-medium text-text-secondary">
          Data Source Health
        </h3>
        <div className="flex gap-3">{healthCards}</div>
      </section>

      {/* Cache stats */}
      {cacheData && (
        <section>
          <h3 className="mb-3 text-sm font-medium text-text-secondary">
            Cache
          </h3>
          <div className="flex gap-4 text-sm text-text-primary">
            <span>Hits: {cacheData.hits}</span>
            <span>Misses: {cacheData.misses}</span>
            <span>Sets: {cacheData.sets}</span>
            <span>Keys: {cacheData.key_count}</span>
          </div>
        </section>
      )}

      {/* Scheduled jobs */}
      <section>
        <h3 className="mb-3 text-sm font-medium text-text-secondary">
          Scheduled Jobs
        </h3>
        <Table
          columns={jobColumns}
          data={jobsData ?? []}
          keyExtractor={(j) => j.job_id}
          emptyMessage="Scheduler not running"
        />
      </section>

      {/* History */}
      <section>
        <div className="mb-3 flex items-center gap-3">
          <h3 className="text-sm font-medium text-text-secondary">
            Run History
          </h3>
          <Select
            options={SOURCES}
            value={sourceFilter}
            onChange={(v) => {
              setSourceFilter(v);
              setHistoryPage(1);
            }}
          />
        </div>
        <Table
          columns={historyColumns}
          data={historyData?.runs ?? []}
          keyExtractor={(r) => r.id}
          emptyMessage="No pipeline runs yet"
        />
        <div className="mt-3">
          <Pagination
            page={historyPage}
            totalPages={historyTotalPages}
            onPageChange={setHistoryPage}
          />
        </div>
      </section>
    </div>
  );
}
