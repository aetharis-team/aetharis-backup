import { useTranslation } from "react-i18next";
import { LoadingSpinner } from "@/shared/components";

interface AladinStatusOverlayProps {
  status: string;
  error: string | null;
  sourcesCount: number;
  maxSources: number;
}

export default function AladinStatusOverlay({
  status,
  error,
  sourcesCount,
  maxSources,
}: AladinStatusOverlayProps) {
  const { t } = useTranslation("modules");

  return (
    <>
      {/* Loading overlay */}
      {(status === "loading" || status === "idle") && (
        <div className="absolute inset-0 flex items-center justify-center bg-obsidian">
          <div className="flex flex-col items-center gap-3">
            <LoadingSpinner size="lg" />
            <span className="text-xs text-text-tertiary">
              {t("cosmicQueries.skyView.loading")}
            </span>
          </div>
        </div>
      )}

      {/* Error overlay */}
      {status === "error" && (
        <div className="absolute inset-0 flex items-center justify-center bg-obsidian">
          <div className="flex flex-col items-center gap-2 text-center">
            <p className="text-sm text-red-400">{t("cosmicQueries.skyView.error")}</p>
            {error && <p className="text-xs text-text-tertiary">{error}</p>}
            <a
              href="https://aladin.cds.unistra.fr/AladinLite/"
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-stellar hover:underline"
            >
              {t("cosmicQueries.skyView.errorLink")}
            </a>
          </div>
        </div>
      )}

      {/* WebGL2 unavailable overlay */}
      {status === "no-webgl2" && (
        <div className="absolute inset-0 flex items-center justify-center bg-obsidian">
          <div className="flex flex-col items-center gap-2 text-center px-4">
            <p className="text-sm text-amber-400">{t("cosmicQueries.skyView.noWebGL2")}</p>
            <a
              href="https://aladin.cds.unistra.fr/AladinLite/"
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-stellar hover:underline"
            >
              {t("cosmicQueries.skyView.noWebGL2Link")}
            </a>
          </div>
        </div>
      )}

      {/* Truncation warning */}
      {status === "ready" && sourcesCount > maxSources && (
        <div className="absolute bottom-1 left-1 rounded bg-obsidian/80 px-2 py-0.5 text-xs text-amber-400">
          {t("cosmicQueries.skyView.truncated", { max: maxSources, total: sourcesCount })}
        </div>
      )}
    </>
  );
}
