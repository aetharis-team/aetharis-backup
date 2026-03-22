import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useTLECategories, useTLEData } from "../hooks";

type SortField = "name" | "norad_id" | "epoch" | "inclination" | "period" | "eccentricity";
type SortDir = "asc" | "desc";

const PAGE_SIZE = 25;

function getOmm(sat: Record<string, unknown>, key: string): unknown {
  const omm = sat.omm as Record<string, unknown> | undefined;
  return omm?.[key];
}

function formatEpoch(sat: Record<string, unknown>): string {
  const epoch = sat.epoch as string | null | undefined;
  if (!epoch) return "-";
  const d = new Date(epoch);
  return isNaN(d.getTime()) ? "-" : d.toLocaleDateString();
}

function getNumericField(sat: Record<string, unknown>, ommKey: string): number | null {
  const v = getOmm(sat, ommKey);
  return typeof v === "number" ? v : null;
}

function meanMotionToPeriod(meanMotion: number | null): number | null {
  if (meanMotion === null || meanMotion <= 0) return null;
  return 1440 / meanMotion;
}

function sortValue(sat: Record<string, unknown>, field: SortField): string | number {
  switch (field) {
    case "name":
      return (sat.name as string) ?? "";
    case "norad_id":
      return (sat.norad_id as number) ?? 0;
    case "epoch":
      return (sat.epoch as string) ?? "";
    case "inclination":
      return getNumericField(sat, "INCLINATION") ?? 0;
    case "period":
      return meanMotionToPeriod(getNumericField(sat, "MEAN_MOTION")) ?? 0;
    case "eccentricity":
      return getNumericField(sat, "ECCENTRICITY") ?? 0;
  }
}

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
        <div className="rounded-lg border border-alert/30 bg-alert/5 p-4 text-sm text-alert">
          {t("launchRisk.tle.error")}
        </div>
      )}

      {selectedCategory && tleData.data && (
        <>
          <div className="text-xs text-text-tertiary">
            {t("launchRisk.tle.showing", {
              filtered: filtered.length,
              total: tleData.data.count,
            })}
          </div>

          <div className="overflow-x-auto rounded-lg border border-graphite">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-graphite bg-obsidian">
                  {COLUMNS.map((col) => (
                    <th
                      key={col.field}
                      onClick={() => handleSort(col.field)}
                      className="cursor-pointer px-3 py-2 text-left text-xs font-medium text-text-secondary hover:text-text-primary"
                    >
                      {col.label}
                      {sortField === col.field && (
                        <span className="ml-1">{sortDir === "asc" ? "^" : "v"}</span>
                      )}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {pageData.map((sat, i) => {
                  const inclination = getNumericField(sat, "INCLINATION");
                  const period = meanMotionToPeriod(getNumericField(sat, "MEAN_MOTION"));
                  const eccentricity = getNumericField(sat, "ECCENTRICITY");
                  return (
                    <tr
                      key={`${sat.norad_id}-${i}`}
                      className="border-b border-graphite/50 hover:bg-graphite/20"
                    >
                      <td className="px-3 py-2 font-medium text-text-primary">
                        {(sat.name as string) ?? "-"}
                      </td>
                      <td className="px-3 py-2 text-text-secondary">
                        {(sat.norad_id as number) ?? "-"}
                      </td>
                      <td className="px-3 py-2 text-text-secondary">{formatEpoch(sat)}</td>
                      <td className="px-3 py-2 text-text-secondary">
                        {inclination !== null ? `${inclination.toFixed(2)}` : "-"}
                      </td>
                      <td className="px-3 py-2 text-text-secondary">
                        {period !== null ? `${period.toFixed(1)}` : "-"}
                      </td>
                      <td className="px-3 py-2 text-text-secondary">
                        {eccentricity !== null ? eccentricity.toFixed(6) : "-"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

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
