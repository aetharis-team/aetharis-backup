import { useTranslation } from "react-i18next";
import { crossmatchCatalogLabels, type CrossmatchOpts } from "../types";

interface CrossmatchOptionsProps {
  opts: CrossmatchOpts;
  onChange: (updater: (prev: CrossmatchOpts) => CrossmatchOpts) => void;
}

export default function CrossmatchOptions({ opts, onChange }: CrossmatchOptionsProps) {
  const { t } = useTranslation("modules");

  return (
    <div className="space-y-3">
      <div>
        <label htmlFor="max-sep" className="mb-1 block text-sm text-text-secondary">
          {t("cosmicQueries.search.maxSeparation")}
        </label>
        <input
          id="max-sep"
          type="number"
          min={0.5}
          max={10}
          step={0.1}
          value={opts.max_sep_arcsec}
          onChange={(e) =>
            onChange((o) => ({ ...o, max_sep_arcsec: parseFloat(e.target.value) || 2.0 }))
          }
          className="w-32 rounded border border-graphite bg-slate px-3 py-2 font-data text-sm text-text-primary focus:border-stellar focus:outline-none"
        />
      </div>
      <p className="text-sm font-medium text-text-secondary">{t("cosmicQueries.search.includeCatalogs")}</p>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        {Object.entries(crossmatchCatalogLabels).map(([key, label]) => (
          <label key={key} className="flex items-center gap-2 text-sm text-text-primary">
            <input
              type="checkbox"
              checked={opts[key as keyof typeof opts] as boolean}
              onChange={(e) =>
                onChange((o) => ({ ...o, [key]: e.target.checked }))
              }
              className="accent-stellar"
            />
            {label}
          </label>
        ))}
      </div>
    </div>
  );
}
