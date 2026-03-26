import { formatEpoch, getNumericField, meanMotionToPeriod } from "../tabs/tle-utils";
import type { SortDir, SortField } from "../tabs/tle-utils";
import type { TLESatellite } from "../types-tle";

interface Props {
  pageData: TLESatellite[];
  columns: { field: SortField; label: string }[];
  sortField: SortField;
  sortDir: SortDir;
  onSort: (field: SortField) => void;
}

export default function TLESatelliteTable({ pageData, columns, sortField, sortDir, onSort }: Props) {
  return (
    <div className="overflow-x-auto rounded-lg border border-graphite">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-graphite bg-obsidian">
            {columns.map((col) => (
              <th
                key={col.field}
                onClick={() => onSort(col.field)}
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
                  {sat.name ?? "-"}
                </td>
                <td className="px-3 py-2 text-text-secondary">
                  {sat.norad_id ?? "-"}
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
  );
}
