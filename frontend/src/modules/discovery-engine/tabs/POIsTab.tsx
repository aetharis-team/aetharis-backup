import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Button, CenteredSpinner, Modal } from "@/shared/components";
import { usePOIs, useUpdatePOIStatus, useInterpretPOI, useDeletePOI } from "../hooks";
import type { POIStatus } from "@/api/types";
import POICard from "../components/POICard";
import POIDetailModal from "../components/POIDetailModal";
import POIsFiltersBar from "./components/POIsFiltersBar";
import { usePOIsFilters } from "./hooks";

export default function POIsTab() {
  const { t } = useTranslation("modules");
  const [interpretError, setInterpretError] = useState<string | null>(null);
  const [selectedPoiId, setSelectedPoiId] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<{ id: string; sourceId: string } | null>(null);

  const {
    statusFilter, setStatusFilter,
    minScore, setMinScore,
    sortField, setSortField,
    sortDesc, setSortDesc,
    appliedFilters,
    handleApply,
    handlePrev,
    handleNext,
    offset,
    pageSize,
  } = usePOIsFilters();

  const { data, isLoading, isError } = usePOIs(appliedFilters);
  const updateStatus = useUpdatePOIStatus();
  const interpretMutation = useInterpretPOI();
  const deleteMutation = useDeletePOI();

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

  const total = data?.total ?? 0;

  return (
    <div className="space-y-4">
      <POIsFiltersBar
        statusFilter={statusFilter}
        onStatusChange={setStatusFilter}
        minScore={minScore}
        onMinScoreChange={setMinScore}
        sortField={sortField}
        onSortFieldChange={setSortField}
        sortDesc={sortDesc}
        onSortDescChange={setSortDesc}
        onApply={handleApply}
      />

      {interpretError && (
        <p className="text-sm text-flare" role="alert">{interpretError}</p>
      )}

      {/* Count */}
      <p className="text-sm text-text-secondary">{total} {t("discoveryEngine.pois.title")}</p>

      {/* Loading */}
      {isLoading && <CenteredSpinner />}

      {/* Error state */}
      {isError && (
        <div className="rounded-lg border border-alert/30 bg-alert/5 p-4 text-sm text-alert" role="alert">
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
      {total > pageSize && (
        <div className="flex items-center justify-between">
          <button
            onClick={handlePrev}
            disabled={offset === 0}
            className="rounded border border-graphite px-3 py-1 text-sm text-text-secondary hover:bg-slate disabled:opacity-40"
          >
            {t("discoveryEngine.pois.prev")}
          </button>
          <span className="text-xs text-text-tertiary">
            {offset + 1}-{Math.min(offset + pageSize, total)} {t("discoveryEngine.pois.of")} {total}
          </span>
          <button
            onClick={handleNext}
            disabled={offset + pageSize >= total}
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
