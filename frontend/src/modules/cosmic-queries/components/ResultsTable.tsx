import { useState, useMemo, useCallback, useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { findSourceId } from "../utils/sourceUtils";
import type { CatalogRow } from "../types";
import type { ColumnMeta } from "@/api/types";

interface ResultsTableProps {
  data: CatalogRow[];
  columnMeta?: Record<string, ColumnMeta>;
  selectedSourceId?: string | null;
  onRowClick?: (sourceId: string) => void;
}

type SortDir = "asc" | "desc";

const PAGE_SIZES = [10, 25, 50] as const;

export default function ResultsTable({ data, columnMeta, selectedSourceId, onRowClick }: ResultsTableProps) {
  const { t } = useTranslation("modules");
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<SortDir>("asc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number>(PAGE_SIZES[0]);
  const selectedRowRef = useRef<HTMLTableRowElement>(null);

  const columns = useMemo(() => {
    if (data.length === 0) return [];
    const first = data[0];
    return first ? Object.keys(first) : [];
  }, [data]);

  const sorted = useMemo(() => {
    if (!sortKey) return data;
    return [...data].sort((a, b) => {
      const va = a[sortKey];
      const vb = b[sortKey];
      if (va == null && vb == null) return 0;
      if (va == null) return 1;
      if (vb == null) return -1;
      if (typeof va === "number" && typeof vb === "number") {
        return sortDir === "asc" ? va - vb : vb - va;
      }
      const sa = String(va);
      const sb = String(vb);
      return sortDir === "asc" ? sa.localeCompare(sb) : sb.localeCompare(sa);
    });
  }, [data, sortKey, sortDir]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const paged = sorted.slice((page - 1) * pageSize, page * pageSize);

  const handleSort = useCallback(
    (key: string) => {
      if (sortKey === key) {
        setSortDir((d) => (d === "asc" ? "desc" : "asc"));
      } else {
        setSortKey(key);
        setSortDir("asc");
      }
      setPage(1);
    },
    [sortKey],
  );

  // Scroll to selected row when selectedSourceId changes
  useEffect(() => {
    if (selectedSourceId && selectedRowRef.current) {
      selectedRowRef.current.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [selectedSourceId]);

  if (data.length === 0) {
    return <p className="text-sm text-text-tertiary">{t("cosmicQueries.table.noResults")}</p>;
  }

  return (
    <div>
      <div className="overflow-x-auto rounded border border-graphite">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate text-text-secondary">
            <tr>
              {columns.map((col) => {
                const meta = columnMeta?.[col];
                return (
                  <th
                    key={col}
                    onClick={() => handleSort(col)}
                    className="cursor-pointer px-3 py-2 font-medium select-none hover:text-text-primary"
                    title={meta ? `UCD: ${meta.ucd}${meta.description ? ` -- ${meta.description}` : ""}` : undefined}
                  >
                    <span>{col}</span>
                    {meta?.unit && (
                      <span className="ml-1 text-xs font-normal text-text-tertiary">
                        [{meta.unit}]
                      </span>
                    )}
                    {sortKey === col && (
                      <span className="ml-1" aria-label={`sorted ${sortDir}`}>
                        {sortDir === "asc" ? " \u2191" : " \u2193"}
                      </span>
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-graphite">
            {paged.map((row, i) => {
              const rowSourceId = findSourceId(row);
              const isSelected = selectedSourceId != null && rowSourceId === selectedSourceId;
              return (
                <tr
                  key={rowSourceId ?? `row-${(page - 1) * pageSize + i}`}
                  ref={isSelected ? selectedRowRef : undefined}
                  onClick={() => {
                    if (onRowClick && rowSourceId) {
                      onRowClick(rowSourceId);
                    }
                  }}
                  className={`${onRowClick ? "cursor-pointer" : ""} ${
                    isSelected
                      ? "bg-stellar/10 border-l-2 border-stellar"
                      : "hover:bg-slate/50"
                  }`}
                >
                  {columns.map((col) => (
                    <td key={col} className="px-3 py-1.5 font-data text-sm">
                      {row[col] != null ? String(row[col]) : "-"}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="mt-3 flex items-center justify-between text-sm text-text-secondary">
        <div className="flex items-center gap-2">
          <span>{t("cosmicQueries.table.rows")}</span>
          <select
            value={pageSize}
            onChange={(e) => {
              setPageSize(Number(e.target.value));
              setPage(1);
            }}
            className="rounded border border-graphite bg-slate px-2 py-1 text-text-primary"
            aria-label="Rows per page"
          >
            {PAGE_SIZES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page <= 1}
            className="rounded px-2 py-1 hover:bg-slate disabled:opacity-40"
          >
            {t("cosmicQueries.table.prev")}
          </button>
          <span>
            {page} / {totalPages}
          </span>
          <button
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page >= totalPages}
            className="rounded px-2 py-1 hover:bg-slate disabled:opacity-40"
          >
            {t("cosmicQueries.table.next")}
          </button>
        </div>
      </div>
    </div>
  );
}
