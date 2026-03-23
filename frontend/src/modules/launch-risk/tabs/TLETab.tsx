import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { QueryErrorAlert } from "@/shared/components";
import TLESatelliteTable from "../components/TLESatelliteTable";
import { useTLECategories, useTLEData } from "../hooks";
import { sortValue } from "./tle-utils";
import type { SortDir, SortField } from "./tle-utils";

const PAGE_SIZE = 25;

export default function TLETab() {
  const { t } = useTranslation("modules");
  const categories = useTLECategories();
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const tleData = useTLEData(selectedCategory, 500);

  const [search, setSearch] = useState("");
  const [sortField, setSortField] = useState<SortField>("name");
  const [sortDir, setSortDir] = useState<SortDir>("asc");
  const [page, setPage] = useState(0);

  function handleSort(field: SortField) {
    if (field === sortField) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortField(field);
      setSortDir("asc");
    }
    setPage(0);
  }

  const filtered = useMemo(() => {
    const sats = tleData.data?.satellites ?? [];
    if (!search) return sats;
    const q = search.toLowerCase();
    return sats.filter((s) => {
      const name = (s.name as string) ?? "";
      const norad = String(s.norad_id ?? "");
      return name.toLowerCase().includes(q) || norad.includes(q);
    });
  }, [tleData.data, search]);

  const sorted = useMemo(() => {
    const arr = [...filtered];
    arr.sort((a, b) => {
      const va = sortValue(a, sortField);
      const vb = sortValue(b, sortField);
      if (va < vb) return sortDir === "asc" ? -1 : 1;
      if (va > vb) return sortDir === "asc" ? 1 : -1;
      return 0;
    });
    return arr;
  }, [filtered, sortField, sortDir]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / PAGE_SIZE));
  const pageData = sorted.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);

  const categoryEntries = categories.data
    ? Object.entries(categories.data.categories)
    : [];

  function handleCategoryChange(cat: string) {
    setSelectedCategory(cat || null);
    setSearch("");
    setPage(0);
  }

  const COLUMNS: { field: SortField; label: string }[] = [
    { field: "name", label: t("launchRisk.tle.columns.name") },
    { field: "norad_id", label: t("launchRisk.tle.columns.noradId") },
    { field: "epoch", label: t("launchRisk.tle.columns.epoch") },
    { field: "inclination", label: t("launchRisk.tle.columns.inclination") },
    { field: "period", label: t("launchRisk.tle.columns.period") },
    { field: "eccentricity", label: t("launchRisk.tle.columns.eccentricity") },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <select
          value={selectedCategory ?? ""}
          onChange={(e) => handleCategoryChange(e.target.value)}
          className="rounded-md border border-graphite bg-obsidian px-3 py-2 text-sm text-text-primary"
        >
          <option value="">{t("launchRisk.tle.selectCategory")}</option>
          {categoryEntries.map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>

        {selectedCategory && (
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(0);
            }}
            placeholder={t("launchRisk.tle.searchPlaceholder")}
            className="rounded-md border border-graphite bg-obsidian px-3 py-2 text-sm text-text-primary placeholder:text-text-tertiary"
          />
        )}
      </div>

      {!selectedCategory && (
        <div className="rounded-lg border border-graphite bg-obsidian p-8 text-center text-sm text-text-tertiary">
          {t("launchRisk.tle.selectPrompt")}
        </div>
      )}

      {selectedCategory && tleData.isLoading && (
        <div className="text-sm text-text-tertiary">{t("launchRisk.tle.loading")}</div>
      )}

      {selectedCategory && tleData.isError && (
        <QueryErrorAlert>{t("launchRisk.tle.error")}</QueryErrorAlert>
      )}

      {selectedCategory && tleData.data && (
        <>
          <div className="text-xs text-text-tertiary">
            {t("launchRisk.tle.showing", {
              filtered: filtered.length,
              total: tleData.data.count,
            })}
          </div>

          <TLESatelliteTable
            pageData={pageData}
            columns={COLUMNS}
            sortField={sortField}
            sortDir={sortDir}
            onSort={handleSort}
          />

          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-2 text-sm">
              <button
                type="button"
                disabled={page === 0}
                onClick={() => setPage((p) => p - 1)}
                className="rounded px-2 py-1 text-text-secondary hover:bg-graphite/30 disabled:opacity-30"
              >
                &lt;
              </button>
              <span className="text-text-tertiary">
                {page + 1} / {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages - 1}
                onClick={() => setPage((p) => p + 1)}
                className="rounded px-2 py-1 text-text-secondary hover:bg-graphite/30 disabled:opacity-30"
              >
                &gt;
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
