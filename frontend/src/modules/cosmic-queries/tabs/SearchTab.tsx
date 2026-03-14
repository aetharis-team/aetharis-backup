import { useState, useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Button, LoadingSpinner } from "@/shared/components";
import CoordinateInput from "../components/CoordinateInput";
import CatalogSelector from "../components/CatalogSelector";
import NameResolver from "../components/NameResolver";
import NLQueryInput from "../components/NLQueryInput";
import { useCatalogs, useQueryCatalog, useCrossmatch, useLLMStatus } from "../api";
import type { QueryResponse, CrossmatchParams, InterpretQueryResponse } from "../types";

type SearchMode = "search" | "crossmatch";

interface SearchTabProps {
  onSearchResults: (response: QueryResponse) => void;
  onCrossmatchResults: (response: QueryResponse) => void;
  loadedParams?: Record<string, unknown> | null;
  onParamsConsumed?: () => void;
}

const defaultCrossmatchOptions: Omit<CrossmatchParams, "ra" | "dec" | "radius" | "limit" | "offset"> = {
  max_sep_arcsec: 2.0,
  include_2mass: true,
  include_sdss: false,
  include_allwise: false,
  include_panstarrs: false,
  include_galex: false,
  include_apass: false,
  include_hipparcos: false,
};

const crossmatchCatalogLabels: Record<string, string> = {
  include_2mass: "2MASS",
  include_sdss: "SDSS",
  include_allwise: "AllWISE",
  include_panstarrs: "Pan-STARRS",
  include_galex: "GALEX",
  include_apass: "APASS",
  include_hipparcos: "Hipparcos",
};

export default function SearchTab({ onSearchResults, onCrossmatchResults, loadedParams, onParamsConsumed }: SearchTabProps) {
  const { t } = useTranslation("modules");
  const [mode, setMode] = useState<SearchMode>("search");
  const [coords, setCoords] = useState({ ra: 0, dec: 0, radius: 0.1 });
  const [selectedCatalogs, setSelectedCatalogs] = useState<string[]>(["gaia"]);
  const [crossmatchOpts, setCrossmatchOpts] = useState(defaultCrossmatchOptions);
  const [limit, setLimit] = useState(500);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [coordsTouched, setCoordsTouched] = useState(false);

  // Apply loaded query params from history/saved queries
  useEffect(() => {
    if (!loadedParams) return;
    const p = loadedParams;
    if (typeof p.ra === "number" && typeof p.dec === "number") {
      setCoords({
        ra: p.ra,
        dec: p.dec,
        radius: typeof p.radius === "number" ? p.radius : 0.1,
      });
      setCoordsTouched(true);
    }
    if (typeof p.limit === "number") setLimit(p.limit);
    if (Array.isArray(p.catalogs) && p.catalogs.length > 0) {
      setSelectedCatalogs(p.catalogs as string[]);
    }
    if (typeof p.max_sep_arcsec === "number") {
      setMode("crossmatch");
      setCrossmatchOpts((prev) => {
        const next = { ...prev };
        if (typeof p.max_sep_arcsec === "number") next.max_sep_arcsec = p.max_sep_arcsec;
        for (const key of Object.keys(crossmatchCatalogLabels)) {
          if (typeof p[key] === "boolean") {
            (next as Record<string, unknown>)[key] = p[key];
          }
        }
        return next as typeof prev;
      });
    }
    onParamsConsumed?.();
  }, [loadedParams, onParamsConsumed]);

  // Query triggers
  const [searchEnabled, setSearchEnabled] = useState(false);
  const [crossmatchEnabled, setCrossmatchEnabled] = useState(false);

  const [nlOpen, setNlOpen] = useState(false);
  const llmStatus = useLLMStatus();

  const handleNLParamsParsed = useCallback(
    (response: InterpretQueryResponse) => {
      if (response.ra != null && response.dec != null) {
        setCoords({
          ra: response.ra,
          dec: response.dec,
          radius: response.radius_deg ?? 0.1,
        });
        setCoordsTouched(true);
      }
      if (response.catalogs && response.catalogs.length > 0) {
        setSelectedCatalogs(response.catalogs);
      }
    },
    [],
  );

  const catalogsQuery = useCatalogs();

  const maxLimit = mode === "crossmatch" ? 5000 : 10000;

  const queryParams = {
    ra: coords.ra,
    dec: coords.dec,
    radius: coords.radius,
    limit: Math.min(limit, maxLimit),
    offset: 0,
    catalogs: selectedCatalogs,
  };

  const crossmatchParams: CrossmatchParams = {
    ra: coords.ra,
    dec: coords.dec,
    radius: coords.radius,
    limit: Math.min(limit, 5000),
    offset: 0,
    ...crossmatchOpts,
  };

  const catalogQuery = useQueryCatalog(queryParams, searchEnabled);
  const crossmatchQuery = useCrossmatch(crossmatchParams, crossmatchEnabled);

  // Forward results to parent (separate callbacks per mode)
  useEffect(() => {
    if (catalogQuery.data && searchEnabled) {
      onSearchResults(catalogQuery.data);
      setSearchEnabled(false);
    }
  }, [catalogQuery.data, searchEnabled, onSearchResults]);

  useEffect(() => {
    if (crossmatchQuery.data && crossmatchEnabled) {
      onCrossmatchResults(crossmatchQuery.data);
      setCrossmatchEnabled(false);
    }
  }, [crossmatchQuery.data, crossmatchEnabled, onCrossmatchResults]);

  const validate = useCallback(() => {
    const errs: Record<string, string> = {};
    if (coords.ra < 0 || coords.ra > 360) errs.ra = t("cosmicQueries.search.raError");
    if (coords.dec < -90 || coords.dec > 90) errs.dec = t("cosmicQueries.search.decError");
    if (coords.radius < 0.001 || coords.radius > 5) errs.radius = t("cosmicQueries.search.radiusError");
    setErrors(errs);
    return Object.keys(errs).length === 0;
  }, [coords, t]);

  const handleSearch = useCallback(() => {
    if (!validate()) return;
    if (mode === "search") {
      setSearchEnabled(true);
    } else {
      setCrossmatchEnabled(true);
    }
  }, [mode, validate]);

  const handleNameResolved = useCallback((ra: number, dec: number) => {
    setCoords((c) => ({ ...c, ra, dec }));
    setCoordsTouched(true);
  }, []);

  const activeQuery = mode === "search" ? catalogQuery : crossmatchQuery;
  const isLoading = catalogQuery.isFetching || crossmatchQuery.isFetching;
  const isDisabled = !coordsTouched;

  return (
    <div className="space-y-6">
      {/* Natural language input (collapsible) */}
      <div className="rounded border border-graphite/50 bg-void/50">
        <button
          onClick={() => setNlOpen(!nlOpen)}
          className="flex w-full items-center justify-between px-3 py-2 text-sm text-text-secondary hover:text-text-primary"
        >
          <span>{t("cosmicQueries.search.naturalLanguage")}</span>
          <span className="text-xs">{nlOpen ? "[-]" : "[+]"}</span>
        </button>
        {nlOpen && (
          <div className="border-t border-graphite/50 px-3 py-3">
            <NLQueryInput
              onParamsParsed={handleNLParamsParsed}
              isLLMAvailable={llmStatus.data?.available ?? false}
            />
          </div>
        )}
      </div>

      {/* Mode toggle */}
      <div className="flex gap-2">
        <button
          onClick={() => setMode("search")}
          className={`rounded px-3 py-1.5 text-sm font-medium transition-colors ${
            mode === "search"
              ? "bg-stellar/15 text-stellar"
              : "text-text-secondary hover:text-text-primary"
          }`}
        >
          {t("cosmicQueries.search.catalogSearch")}
        </button>
        <button
          onClick={() => setMode("crossmatch")}
          className={`rounded px-3 py-1.5 text-sm font-medium transition-colors ${
            mode === "crossmatch"
              ? "bg-stellar/15 text-stellar"
              : "text-text-secondary hover:text-text-primary"
          }`}
        >
          {t("cosmicQueries.search.crossMatch")}
        </button>
      </div>

      {/* Name resolver */}
      <NameResolver onResolved={handleNameResolved} />

      {/* Coordinates */}
      <CoordinateInput value={coords} onChange={(c) => { setCoords(c); setCoordsTouched(true); }} errors={errors} />

      {/* Catalog selector (search mode only) */}
      {mode === "search" && catalogsQuery.data && (
        <div>
          <p className="mb-2 text-sm font-medium text-text-secondary">{t("cosmicQueries.search.catalogs")}</p>
          <CatalogSelector
            catalogs={catalogsQuery.data.catalogs}
            selected={selectedCatalogs}
            onSelectionChange={setSelectedCatalogs}
          />
        </div>
      )}

      {/* Crossmatch options */}
      {mode === "crossmatch" && (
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
              value={crossmatchOpts.max_sep_arcsec}
              onChange={(e) =>
                setCrossmatchOpts((o) => ({ ...o, max_sep_arcsec: parseFloat(e.target.value) || 2.0 }))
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
                  checked={crossmatchOpts[key as keyof typeof crossmatchOpts] as boolean}
                  onChange={(e) =>
                    setCrossmatchOpts((o) => ({ ...o, [key]: e.target.checked }))
                  }
                  className="accent-stellar"
                />
                {label}
              </label>
            ))}
          </div>
        </div>
      )}

      {/* Source limit */}
      <div>
        <label htmlFor="source-limit" className="mb-1 block text-sm text-text-secondary">
          {t("cosmicQueries.search.sourceLimit")}
        </label>
        <div className="flex items-center gap-3">
          <input
            id="source-limit"
            type="range"
            min={10}
            max={maxLimit}
            step={10}
            value={limit}
            onChange={(e) => setLimit(Number(e.target.value))}
            className="w-48 accent-stellar"
          />
          <span className="font-data text-sm text-text-primary">{limit.toLocaleString()}</span>
        </div>
      </div>

      {/* Search button */}
      <div className="flex items-center gap-4">
        <Button onClick={handleSearch} disabled={isDisabled || isLoading} isLoading={isLoading}>
          {t("cosmicQueries.search.submit")}
        </Button>
        {isLoading && <LoadingSpinner size="sm" />}
      </div>

      {/* Error display */}
      {activeQuery.isError && (
        <p className="text-sm text-flare" role="alert">
          {t("cosmicQueries.search.queryFailed")} {activeQuery.error instanceof Error ? activeQuery.error.message : "Unknown error"}
        </p>
      )}
    </div>
  );
}
