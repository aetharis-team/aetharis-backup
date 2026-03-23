import { useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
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
  useClearCache,
} from "../hooks";
import type { CacheSource } from "../api";
import type { Column } from "@/shared/components/Table";
import type { DataSourceHealthResponse, PipelineRunResponse, PipelineJobStatusResponse } from "@/api/types";

const PAGE_SIZE = 10;

const STATUS_VARIANTS: Record<string, "info" | "success" | "warning" | "danger"> = {
  success: "success",
  running: "info",
  pending: "info",
  failed: "danger",
};

export default function PipelineTab() {
  const { t } = useTranslation("admin");
  const { data: healthData } = useSourceHealth();
  const { data: jobsData } = usePipelineStatus();
  const { data: cacheData } = useCacheStats();
  const trigger = useTriggerPipeline();
  const clearCacheMutation = useClearCache();

  const [sourceFilter, setSourceFilter] = useState("");
  const [cacheSource, setCacheSource] = useState<CacheSource>("celestrak");
  const [historyPage, setHistoryPage] = useState(1);

  const { data: historyData } = usePipelineHistory({
    source: sourceFilter || undefined,
    limit: PAGE_SIZE,
    offset: (historyPage - 1) * PAGE_SIZE,
  });

  const SOURCES = [
    { value: "", label: t("pipeline.allSources") },
    { value: "tle", label: "TLE" },
    { value: "vizier", label: "VizieR" },
  ];

  const CACHE_SOURCES = [
    { value: "celestrak", label: "CelesTrak" },
    { value: "spacetrack", label: "SpaceTrack" },
    { value: "vizier", label: "VizieR" },
    { value: "simbad", label: "SIMBAD" },
    { value: "vsx", label: "VSX" },
    { value: "health", label: "Health" },
  ];

  // -- Health cards -----------------------------------------------------------

  const healthCards = (healthData ?? []).map((src: DataSourceHealthResponse) => (
    <Card key={src.source} className="flex-1">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-text-primary">{src.source}</span>
        <Badge variant={src.healthy ? "success" : "warning"}>
          {src.healthy ? t("pipeline.healthy") : t("pipeline.unhealthy")}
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

  const jobColumns: Column<PipelineJobStatusResponse>[] = [
    { key: "name", header: t("pipeline.job") },
    { key: "job_id", header: t("pipeline.id") },
    {
      key: "next_run_time",
      header: t("pipeline.nextRun"),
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
          {t("pipeline.trigger")}
        </Button>
      ),
    },
  ];

  // -- History table ----------------------------------------------------------

  const historyColumns: Column<PipelineRunResponse>[] = [
    { key: "source", header: t("pipeline.source") },
    {
      key: "status",
      header: t("pipeline.status"),
      render: (r) => (
        <Badge variant={STATUS_VARIANTS[r.status] ?? "info"}>{r.status}</Badge>
      ),
    },
    {
      key: "started_at",
      header: t("pipeline.started"),
      render: (r) => new Date(r.started_at).toLocaleString(),
    },
    { key: "records_fetched", header: t("pipeline.records") },
    { key: "triggered_by", header: t("pipeline.triggeredBy") },
    {
      key: "error_message",
      header: t("pipeline.error"),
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
          {t("pipeline.healthTitle")}
        </h3>
        <div className="flex gap-3">{healthCards}</div>
      </section>

      {/* Cache stats */}
      {cacheData && (
        <section>
          <h3 className="mb-3 text-sm font-medium text-text-secondary">
            {t("pipeline.cacheTitle")}
          </h3>
          <div className="flex gap-4 text-sm text-text-primary">
            <span>{t("pipeline.hits")} {cacheData.hits}</span>
            <span>{t("pipeline.misses")} {cacheData.misses}</span>
            <span>{t("pipeline.sets")} {cacheData.sets}</span>
            <span>{t("pipeline.keys")} {cacheData.key_count}</span>
          </div>
          <div className="mt-3 flex items-center gap-3">
            <Select
              options={CACHE_SOURCES}
              value={cacheSource}
              onChange={(v) => setCacheSource(v as CacheSource)}
              aria-label={t("pipeline.cacheSourceLabel", "Cache source")}
            />
            <Button
              variant="secondary"
              size="sm"
              disabled={clearCacheMutation.isPending}
              onClick={() => {
                clearCacheMutation.mutate(cacheSource, {
                  onSuccess: () => {
                    toast.success(t("pipeline.clearCacheSuccess", { source: cacheSource }));
                  },
                  onError: () => {
                    toast.error(t("pipeline.clearCacheError", { source: cacheSource }));
                  },
                });
              }}
            >
              {t("pipeline.clearCache")}
            </Button>
          </div>
        </section>
      )}

      {/* Scheduled jobs */}
      <section>
        <h3 className="mb-3 text-sm font-medium text-text-secondary">
          {t("pipeline.jobsTitle")}
        </h3>
        <Table
          columns={jobColumns}
          data={jobsData ?? []}
          keyExtractor={(j) => j.job_id}
          emptyMessage={t("pipeline.schedulerOff")}
        />
      </section>

      {/* History */}
      <section>
        <div className="mb-3 flex items-center gap-3">
          <h3 className="text-sm font-medium text-text-secondary">
            {t("pipeline.historyTitle")}
          </h3>
          <Select
            options={SOURCES}
            value={sourceFilter}
            onChange={(v) => {
              setSourceFilter(v);
              setHistoryPage(1);
            }}
            aria-label={t("pipeline.sourceFilterLabel", "Filter by source")}
          />
        </div>
        <Table
          columns={historyColumns}
          data={historyData?.runs ?? []}
          keyExtractor={(r) => r.id}
          emptyMessage={t("pipeline.noRuns")}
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
