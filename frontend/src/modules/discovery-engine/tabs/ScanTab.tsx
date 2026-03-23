import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Card, CenteredSpinner } from "@/shared/components";
import { useScan } from "../hooks";
import { scoreColor } from "../utils";
import type { ScanRequest, ScanResponse } from "@/api/types";
import ScanForm from "../components/ScanForm";
import StatusBadge from "../components/StatusBadge";

export default function ScanTab() {
  const { t } = useTranslation("modules");
  const scanMutation = useScan();

  const handleScan = useCallback(
    (req: ScanRequest) => {
      scanMutation.mutate(req);
    },
    [scanMutation],
  );

  const results = scanMutation.data as ScanResponse | undefined;

  return (
    <div className="space-y-6">
      <ScanForm onScan={handleScan} isLoading={scanMutation.isPending} />

      {scanMutation.isPending && <CenteredSpinner />}

      {scanMutation.isError && (
        <p className="text-sm text-flare" role="alert">
          {(scanMutation.error as { response?: { data?: { detail?: string } } })
            ?.response?.data?.detail ?? t("discoveryEngine.scan.error")}
        </p>
      )}

      {results && (
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-3">
            <div className="rounded border border-graphite bg-slate p-3 text-center">
              <p className="font-data text-lg text-text-primary">{results.sources_scanned}</p>
              <p className="text-xs text-text-secondary">{t("discoveryEngine.scan.sourcesScanned")}</p>
            </div>
            <div className="rounded border border-graphite bg-slate p-3 text-center">
              <p className="font-data text-lg text-text-primary">{results.anomalies_found}</p>
              <p className="text-xs text-text-secondary">{t("discoveryEngine.scan.anomaliesFound")}</p>
            </div>
            <div className="rounded border border-graphite bg-slate p-3 text-center">
              <p className="font-data text-lg text-text-primary">{results.pois_found}</p>
              <p className="text-xs text-text-secondary">{t("discoveryEngine.scan.poisFound")}</p>
            </div>
          </div>

          {(results.pois?.length ?? 0) > 0 && (
            <div className="space-y-3">
              <h3 className="text-sm font-medium text-text-secondary">{t("discoveryEngine.scan.poisTitle")}</h3>
              {results.pois!.map((poi) => (
                <Card key={poi.id} spectralColor={scoreColor(poi.score)}>
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <span className="font-data text-lg text-text-primary">
                        {poi.score.toFixed(1)}
                      </span>
                      <span className="text-sm text-text-secondary">{poi.rule_name}</span>
                      <StatusBadge status={poi.status as "new" | "reviewed" | "archived" | "false_positive"} />
                    </div>
                    <span className="font-data text-xs text-text-tertiary">
                      {t("discoveryEngine.pois.ra")} {poi.ra.toFixed(4)} {t("discoveryEngine.pois.dec")} {poi.dec.toFixed(4)}
                    </span>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
