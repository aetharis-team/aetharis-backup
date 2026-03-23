import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Button, CenteredSpinner, Modal } from "@/shared/components";
import { usePOIs, useUpdatePOIStatus, useInterpretPOI, useDeletePOI } from "../hooks";
import type { POIStatus } from "@/api/types";
import POICard from "../components/POICard";
import POIDetailModal from "../components/POIDetailModal";

const PAGE_SIZE = 20;

export default function POIsTab() {
  const { t } = useTranslation("modules");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [interpretError, setInterpretError] = useState<string | null>(null);
  const [minScore, setMinScore] = useState<string>("");
  const [sortField, setSortField] = useState<string>("score");
  const [sortDesc, setSortDesc] = useState(true);
  const [selectedPoiId, setSelectedPoiId] = useState<string | null>(null);
  const [appliedFilters, setAppliedFilters] = useState<Record<string, unknown>>({ limit: PAGE_SIZE, offset: 0, order_by: "score", descending: true });
  const [pendingDelete, setPendingDelete] = useState<{ id: string; sourceId: string } | null>(null);

  const { data, isLoading, isError } = usePOIs(appliedFilters);
  const updateStatus = useUpdatePOIStatus();
  const interpretMutation = useInterpretPOI();
  const deleteMutation = useDeletePOI();

  const handleApply = useCallback(() => {
    const filters: Record<string, unknown> = { limit: PAGE_SIZE, offset: 0, order_by: sortField, descending: sortDesc };
    if (statusFilter !== "all") filters.status = statusFilter;
    if (minScore !== "") filters.min_score = parseFloat(minScore);
    setAppliedFilters(filters);
  }, [statusFilter, minScore, sortField, sortDesc]);

  const handleStatusChange = useCallback(
    (poiId: string, status: POIStatus) => {
      updateStatus.mutate(
        { poiId, body: { status } },
        { onError: () => toast.error(t("discoveryEngine.pois.updateError")) },
      );
    },
    [updateStatus, t],
  );

  const handleInterpret = useCallback(
    (poiId: string) => {
      setInterpretError(null);
      interpretMutation.mutate(poiId, {
        onSuccess: (response) => {
          if (!response.success) {
            setInterpretError(response.error ?? t("discoveryEngine.pois.interpretError"));
          }
        },
        onError: () => setInterpretError(t("discoveryEngine.pois.interpretError")),
      });
    },
    [interpretMutation, t],
  );

  const handleDeleteRequest = useCallback(
    (poiId: string) => {
      const poi = data?.pois.find((p) => p.id === poiId);
      setPendingDelete({ id: poiId, sourceId: poi?.source_id ?? poiId });
      setSelectedPoiId(null);
    },
    [data],
  );

  const handleDeleteConfirm = useCallback(() => {
    if (!pendingDelete) return;
    deleteMutation.mutate(pendingDelete.id, {
      onSuccess: () => {
        toast.success(t("discoveryEngine.pois.deleteSuccess"));
        setPendingDelete(null);
      },
      onError: () => toast.error(t("discoveryEngine.pois.deleteError")),
    });
  }, [pendingDelete, deleteMutation, t]);

  const handlePrev = useCallback(() => {
    setAppliedFilters((prev) => ({
      ...prev,
      offset: Math.max(0, (prev.offset as number) - PAGE_SIZE),
    }));
  }, []);

  const handleNext = useCallback(() => {
    setAppliedFilters((prev) => ({
      ...prev,
      offset: (prev.offset as number) + PAGE_SIZE,
    }));
  }, []);

  useEffect(() => {
    if (isError) {
      toast.error(t("discoveryEngine.pois.loadError"));
    }
  }, [isError, t]);

  const offset = (appliedFilters.offset as number) || 0;
  const total = data?.total ?? 0;

  return (
    <div className="space-y-4">
      {/* Filters */}
      <div className="flex items-end gap-4">
        <div>
          <label htmlFor="poi-status-filter" className="mb-1 block text-xs text-text-secondary">
            {t("discoveryEngine.pois.filterStatus")}
          </label>
          <select
            id="poi-status-filter"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded border border-graphite bg-slate px-3 py-1.5 text-sm text-text-primary"
          >
            <option value="all">{t("discoveryEngine.pois.all")}</option>
            <option value="new">{t("discoveryEngine.pois.new")}</option>
            <option value="reviewed">{t("discoveryEngine.pois.reviewed")}</option>
            <option value="archived">{t("discoveryEngine.pois.archived")}</option>
            <option value="false_positive">{t("discoveryEngine.pois.falsePositive")}</option>
          </select>
        </div>
        <div>
          <label htmlFor="poi-min-score" className="mb-1 block text-xs text-text-secondary">
            {t("discoveryEngine.pois.minScore")}
          </label>
          <input
            id="poi-min-score"
            type="number"
            value={minScore}
            onChange={(e) => setMinScore(e.target.value)}
            min={0}
            max={100}
            step="any"
            placeholder="0"
            className="w-24 rounded border border-graphite bg-slate px-3 py-1.5 font-data text-sm text-text-primary placeholder:text-text-tertiary"
          />
        </div>
        <div>
          <label htmlFor="poi-sort" className="mb-1 block text-xs text-text-secondary">
            {t("discoveryEngine.pois.sortBy")}
          </label>
          <select
            id="poi-sort"
            value={sortField}
            onChange={(e) => setSortField(e.target.value)}
            className="rounded border border-graphite bg-slate px-3 py-1.5 text-sm text-text-primary"
          >
            <option value="score">{t("discoveryEngine.pois.score")}</option>
            <option value="created_at">{t("discoveryEngine.pois.date")}</option>
            <option value="source_id">{t("discoveryEngine.pois.name")}</option>
          </select>
        </div>
        <div>
          <label htmlFor="poi-sort-dir" className="mb-1 block text-xs text-text-secondary">
            {t("discoveryEngine.pois.order")}
          </label>
          <select
            id="poi-sort-dir"
            value={sortDesc ? "desc" : "asc"}
            onChange={(e) => setSortDesc(e.target.value === "desc")}
            className="rounded border border-graphite bg-slate px-3 py-1.5 text-sm text-text-primary"
          >
            <option value="desc">{t("discoveryEngine.pois.descending")}</option>
            <option value="asc">{t("discoveryEngine.pois.ascending")}</option>
          </select>
        </div>
        <button
          onClick={handleApply}
          className="rounded bg-stellar px-4 py-1.5 text-sm font-medium text-obsidian hover:bg-stellar/90"
        >
          {t("discoveryEngine.pois.apply")}
        </button>
      </div>

      {interpretError && (
        <p className="text-sm text-flare" role="alert">{interpretError}</p>
      )}

      {/* Count */}
      <p className="text-sm text-text-secondary">{total} {t("discoveryEngine.pois.title")}</p>

      {/* Loading */}
      {isLoading && <CenteredSpinner />}

      {/* Error state */}
      {isError && (
        <div className="rounded-lg border border-alert/30 bg-alert/5 p-4 text-sm text-alert">
          {t("discoveryEngine.pois.loadError")}
        </div>
      )}

      {/* Empty state */}
      {!isLoading && !isError && total === 0 && (
        <p className="py-8 text-center text-sm text-text-tertiary">{t("discoveryEngine.pois.empty")}</p>
      )}

      {/* POI list */}
      {data && data.pois.length > 0 && (
        <div className="space-y-3">
          {data.pois.map((poi) => (
            <POICard
              key={poi.id}
              poi={poi}
              onStatusChange={handleStatusChange}
              onInterpret={handleInterpret}
              isInterpreting={interpretMutation.isPending}
              onOpenDetail={setSelectedPoiId}
            />
          ))}
        </div>
      )}

      {/* Pagination */}
      {total > PAGE_SIZE && (
        <div className="flex items-center justify-between">
          <button
            onClick={handlePrev}
            disabled={offset === 0}
            className="rounded border border-graphite px-3 py-1 text-sm text-text-secondary hover:bg-slate disabled:opacity-40"
          >
            {t("discoveryEngine.pois.prev")}
          </button>
          <span className="text-xs text-text-tertiary">
            {offset + 1}-{Math.min(offset + PAGE_SIZE, total)} {t("discoveryEngine.pois.of")} {total}
          </span>
          <button
            onClick={handleNext}
            disabled={offset + PAGE_SIZE >= total}
            className="rounded border border-graphite px-3 py-1 text-sm text-text-secondary hover:bg-slate disabled:opacity-40"
          >
            {t("discoveryEngine.pois.next")}
          </button>
        </div>
      )}

      {/* Detail modal */}
      <POIDetailModal
        poiId={selectedPoiId}
        onClose={() => setSelectedPoiId(null)}
        onInterpret={handleInterpret}
        onDelete={handleDeleteRequest}
        isInterpreting={interpretMutation.isPending}
        isDeleting={deleteMutation.isPending}
      />

      {/* Delete confirmation modal */}
      <Modal open={pendingDelete !== null} onClose={() => setPendingDelete(null)}>
        <div className="space-y-4">
          <h3 className="text-lg font-medium text-text-primary">
            {t("discoveryEngine.pois.deleteConfirmTitle")}
          </h3>
          <p className="text-sm text-text-secondary">
            {t("discoveryEngine.pois.deleteConfirmMessage", { sourceId: pendingDelete?.sourceId })}
          </p>
          <div className="flex justify-end gap-3">
            <Button variant="ghost" size="sm" onClick={() => setPendingDelete(null)}>
              {t("discoveryEngine.pois.cancel")}
            </Button>
            <Button
              variant="danger"
              size="sm"
              onClick={handleDeleteConfirm}
              isLoading={deleteMutation.isPending}
            >
              {t("discoveryEngine.pois.confirmDelete")}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
