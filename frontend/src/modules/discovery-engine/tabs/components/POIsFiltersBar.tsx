import { useTranslation } from "react-i18next";

interface POIsFiltersBarProps {
  statusFilter: string;
  onStatusChange: (value: string) => void;
  minScore: string;
  onMinScoreChange: (value: string) => void;
  sortField: string;
  onSortFieldChange: (value: string) => void;
  sortDesc: boolean;
  onSortDescChange: (value: boolean) => void;
  onApply: () => void;
}

export default function POIsFiltersBar({
  statusFilter,
  onStatusChange,
  minScore,
  onMinScoreChange,
  sortField,
  onSortFieldChange,
  sortDesc,
  onSortDescChange,
  onApply,
}: POIsFiltersBarProps) {
  const { t } = useTranslation("modules");

  return (
    <div className="flex items-end gap-4">
      <div>
        <label htmlFor="poi-status-filter" className="mb-1 block text-xs text-text-secondary">
          {t("discoveryEngine.pois.filterStatus")}
        </label>
        <select
          id="poi-status-filter"
          value={statusFilter}
          onChange={(e) => onStatusChange(e.target.value)}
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
          onChange={(e) => onMinScoreChange(e.target.value)}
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
          onChange={(e) => onSortFieldChange(e.target.value)}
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
          onChange={(e) => onSortDescChange(e.target.value === "desc")}
          className="rounded border border-graphite bg-slate px-3 py-1.5 text-sm text-text-primary"
        >
          <option value="desc">{t("discoveryEngine.pois.descending")}</option>
          <option value="asc">{t("discoveryEngine.pois.ascending")}</option>
        </select>
      </div>
      <button
        onClick={onApply}
        className="rounded bg-stellar px-4 py-1.5 text-sm font-medium text-obsidian hover:bg-stellar/90"
      >
        {t("discoveryEngine.pois.apply")}
      </button>
    </div>
  );
}
