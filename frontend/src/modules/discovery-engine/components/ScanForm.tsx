import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import type { ScanRequest } from "@/api/types";

interface ScanFormProps {
  onScan: (req: ScanRequest) => void;
  isLoading?: boolean;
}

export default function ScanForm({ onScan, isLoading }: ScanFormProps) {
  const { t } = useTranslation("modules");
  const [target, setTarget] = useState("");
  const [ra, setRa] = useState("");
  const [dec, setDec] = useState("");
  const [radius, setRadius] = useState("0.1");
  const [matchExternal, setMatchExternal] = useState(false);

  const hasTarget = target.trim().length > 0;
  const hasCoords = ra !== "" && dec !== "";
  const canSubmit = (hasTarget || hasCoords) && !isLoading;

  const handleSubmit = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      const req: ScanRequest = {
        radius_deg: parseFloat(radius) || 0.1,
        match_external: matchExternal,
      };
      if (hasTarget) {
        req.target = target.trim();
      }
      if (hasCoords) {
        req.ra = parseFloat(ra);
        req.dec = parseFloat(dec);
      }
      onScan(req);
    },
    [target, ra, dec, radius, matchExternal, hasTarget, hasCoords, onScan],
  );

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <div>
          <label htmlFor="scan-target" className="mb-1 block text-xs text-text-secondary">
            {t("discoveryEngine.scan.target")}
          </label>
          <input
            id="scan-target"
            type="text"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            placeholder={t("discoveryEngine.scan.targetPlaceholder")}
            className="w-full rounded border border-graphite bg-slate px-3 py-1.5 text-sm text-text-primary placeholder:text-text-tertiary"
          />
        </div>
        <div>
          <label htmlFor="scan-ra" className="mb-1 block text-xs text-text-secondary">
            {t("discoveryEngine.scan.ra")}
          </label>
          <input
            id="scan-ra"
            type="number"
            value={ra}
            onChange={(e) => setRa(e.target.value)}
            min={0}
            max={360}
            step="any"
            aria-label="RA"
            placeholder={t("discoveryEngine.scan.raPlaceholder")}
            className="w-full rounded border border-graphite bg-slate px-3 py-1.5 font-data text-sm text-text-primary placeholder:text-text-tertiary"
          />
        </div>
        <div>
          <label htmlFor="scan-dec" className="mb-1 block text-xs text-text-secondary">
            {t("discoveryEngine.scan.dec")}
          </label>
          <input
            id="scan-dec"
            type="number"
            value={dec}
            onChange={(e) => setDec(e.target.value)}
            min={-90}
            max={90}
            step="any"
            aria-label="Dec"
            placeholder={t("discoveryEngine.scan.decPlaceholder")}
            className="w-full rounded border border-graphite bg-slate px-3 py-1.5 font-data text-sm text-text-primary placeholder:text-text-tertiary"
          />
        </div>
        <div>
          <label htmlFor="scan-radius" className="mb-1 block text-xs text-text-secondary">
            {t("discoveryEngine.scan.radiusDeg")}
          </label>
          <input
            id="scan-radius"
            type="number"
            value={radius}
            onChange={(e) => setRadius(e.target.value)}
            min={0.001}
            max={5}
            step="any"
            className="w-full rounded border border-graphite bg-slate px-3 py-1.5 font-data text-sm text-text-primary placeholder:text-text-tertiary"
          />
        </div>
      </div>
      <div className="flex items-center justify-between">
        <label className="flex items-center gap-2 text-sm text-text-secondary">
          <input
            type="checkbox"
            checked={matchExternal}
            onChange={(e) => setMatchExternal(e.target.checked)}
            className="accent-stellar"
          />
          {t("discoveryEngine.scan.matchExternal")}
        </label>
        <Button size="md" isLoading={isLoading} disabled={!canSubmit}>
          {t("discoveryEngine.scan.submit")}
        </Button>
      </div>
    </form>
  );
}
