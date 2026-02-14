import { useState, useCallback } from "react";
import { Button, LoadingSpinner } from "@/shared/components";
import CoordinateInput from "../components/CoordinateInput";
import CatalogSelector from "../components/CatalogSelector";
import NameResolver from "../components/NameResolver";
import { useCatalogs, useQueryCatalog, useCrossmatch } from "../api";
import type { QueryResponse, CrossmatchParams } from "../types";

type SearchMode = "search" | "crossmatch";

interface SearchTabProps {
  onResults: (response: QueryResponse) => void;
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

export default function SearchTab({ onResults }: SearchTabProps) {
  const [mode, setMode] = useState<SearchMode>("search");
  const [coords, setCoords] = useState({ ra: 0, dec: 0, radius: 0.1 });
  const [selectedCatalogs, setSelectedCatalogs] = useState<string[]>(["gaia"]);
  const [crossmatchOpts, setCrossmatchOpts] = useState(defaultCrossmatchOptions);
  const [errors, setErrors] = useState<Record<string, string>>({});

  // Query triggers
  const [searchEnabled, setSearchEnabled] = useState(false);
  const [crossmatchEnabled, setCrossmatchEnabled] = useState(false);

  const catalogsQuery = useCatalogs();

  const queryParams = {
    ra: coords.ra,
    dec: coords.dec,
    radius: coords.radius,
    limit: 500,
    offset: 0,
    catalogs: selectedCatalogs,
  };

  const crossmatchParams: CrossmatchParams = {
    ra: coords.ra,
    dec: coords.dec,
    radius: coords.radius,
    limit: 500,
    offset: 0,
    ...crossmatchOpts,
  };

  const catalogQuery = useQueryCatalog(queryParams, searchEnabled);
  const crossmatchQuery = useCrossmatch(crossmatchParams, crossmatchEnabled);

  // Forward results to parent
  const activeQuery = mode === "search" ? catalogQuery : crossmatchQuery;
  if (activeQuery.data && (searchEnabled || crossmatchEnabled)) {
    onResults(activeQuery.data);
    setSearchEnabled(false);
    setCrossmatchEnabled(false);
  }

  const validate = useCallback(() => {
    const errs: Record<string, string> = {};
    if (coords.ra < 0 || coords.ra > 360) errs.ra = "RA must be 0-360";
    if (coords.dec < -90 || coords.dec > 90) errs.dec = "Dec must be -90 to 90";
    if (coords.radius < 0.001 || coords.radius > 5) errs.radius = "Radius must be 0.001-5";
    setErrors(errs);
    return Object.keys(errs).length === 0;
  }, [coords]);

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
  }, []);

  const isLoading = catalogQuery.isFetching || crossmatchQuery.isFetching;
  const isDisabled = coords.ra === 0 && coords.dec === 0;

  return (
    <div className="space-y-6">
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
          Catalog Search
        </button>
        <button
          onClick={() => setMode("crossmatch")}
          className={`rounded px-3 py-1.5 text-sm font-medium transition-colors ${
            mode === "crossmatch"
              ? "bg-stellar/15 text-stellar"
              : "text-text-secondary hover:text-text-primary"
          }`}
        >
          Cross-match
        </button>
      </div>

      {/* Name resolver */}
      <NameResolver onResolved={handleNameResolved} />

      {/* Coordinates */}
      <CoordinateInput value={coords} onChange={setCoords} errors={errors} />

      {/* Catalog selector (search mode only) */}
      {mode === "search" && catalogsQuery.data && (
        <div>
          <p className="mb-2 text-sm font-medium text-text-secondary">Catalogs</p>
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
              Max separation (arcsec)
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
          <p className="text-sm font-medium text-text-secondary">Include catalogs</p>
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

      {/* Search button */}
      <div className="flex items-center gap-4">
        <Button onClick={handleSearch} disabled={isDisabled || isLoading} isLoading={isLoading}>
          {mode === "search" ? "Search" : "Cross-match"}
        </Button>
        {isLoading && <LoadingSpinner size="sm" />}
      </div>

      {/* Error display */}
      {activeQuery.isError && (
        <p className="text-sm text-flare" role="alert">
          Query failed: {activeQuery.error instanceof Error ? activeQuery.error.message : "Unknown error"}
        </p>
      )}
    </div>
  );
}
