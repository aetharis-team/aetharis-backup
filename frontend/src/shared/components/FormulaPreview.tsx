import { useTranslation } from "react-i18next";

interface FormulaPreviewProps {
  result: number | null;
  expression?: string;
  isLoading?: boolean;
  error?: string | null;
}

export default function FormulaPreview({
  result,
  expression,
  isLoading = false,
  error = null,
}: FormulaPreviewProps) {
  const { t } = useTranslation("common");
  return (
    <div className="rounded-lg border border-graphite bg-slate p-3">
      <div className="mb-1 text-xs font-semibold text-text-secondary uppercase">
        {t("formulas.result")}
      </div>

      {error ? (
        <div className="font-data text-sm text-flare">{error}</div>
      ) : isLoading ? (
        <div className="font-data text-lg text-frost">...</div>
      ) : (
        <div className="font-data text-lg text-stellar">
          {result != null ? String(result) : "--"}
        </div>
      )}

      {expression && (
        <div className="mt-2 border-t border-graphite pt-2 font-data text-xs text-text-secondary">
          {expression}
        </div>
      )}
    </div>
  );
}
