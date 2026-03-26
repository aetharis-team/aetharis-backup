import { useState, useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Button, LoadingSpinner } from "@/shared/components";
import CoordinateInput from "../components/CoordinateInput";
import CatalogSelector from "../components/CatalogSelector";
import CrossmatchOptions from "../components/CrossmatchOptions";
import NameResolver from "../components/NameResolver";
import NLQueryInput from "../components/NLQueryInput";
import { useCatalogs, useQueryCatalog, useCrossmatch, useLLMStatus } from "../hooks";
import { useSearchForm } from "./hooks/useSearchForm";
import type { QueryResponse } from "@/api/types";

interface SearchTabProps {
  onSearchResults: (response: QueryResponse, params?: { ra: number; dec: number; radius: number }) => void;
  onCrossmatchResults: (response: QueryResponse) => void;
  loadedParams?: Record<string, unknown> | null;
  onParamsConsumed?: () => void;
}

export default function SearchTab({ onSearchResults, onCrossmatchResults, loadedParams, onParamsConsumed }: SearchTabProps) {
  const { t } = useTranslation("modules");

  const form = useSearchForm({ loadedParams, onParamsConsumed, t });

  const catalogsQuery = useCatalogs();
  const llmStatus = useLLMStatus();

  // Query triggers (kept here to avoid circular dependency with query hooks)
  const [searchEnabled, setSearchEnabled] = useState(false);
  const [crossmatchEnabled, setCrossmatchEnabled] = useState(false);

  const catalogQuery = useQueryCatalog(form.queryParams, searchEnabled);
  const crossmatchQuery = useCrossmatch(form.crossmatchParams, crossmatchEnabled);

  // Forward results to parent
  useEffect(() => {
    if (catalogQuery.data && searchEnabled) {
      onSearchResults(catalogQuery.data, {
        ra: form.queryParams.ra,
        dec: form.queryParams.dec,
        radius: form.queryParams.radius,
      });
      setSearchEnabled(false);
    }
  }, [catalogQuery.data, searchEnabled, onSearchResults, form.queryParams.ra, form.queryParams.dec, form.queryParams.radius]);

  useEffect(() => {
    if (crossmatchQuery.data && crossmatchEnabled) {
      onCrossmatchResults(crossmatchQuery.data);
      setCrossmatchEnabled(false);
    }
  }, [crossmatchQuery.data, crossmatchEnabled, onCrossmatchResults]);

  // Toast on errors
  useEffect(() => {
    if (catalogQuery.isError && searchEnabled) {
      toast.error(t("cosmicQueries.search.searchError"));
      setSearchEnabled(false);
    }
  }, [catalogQuery.isError, searchEnabled, t]);

  useEffect(() => {
    if (crossmatchQuery.isError && crossmatchEnabled) {
      toast.error(t("cosmicQueries.search.searchError"));
      setCrossmatchEnabled(false);
    }
  }, [crossmatchQuery.isError, crossmatchEnabled, t]);

  const handleSearch = useCallback(() => {
    if (!form.validate()) return;
    if (form.mode === "search") {
      setSearchEnabled(true);
    } else {
      setCrossmatchEnabled(true);
    }
  }, [form]);

  const activeQuery = form.mode === "search" ? catalogQuery : crossmatchQuery;
  const isLoading = catalogQuery.isFetching || crossmatchQuery.isFetching;

  return (
    <div className="space-y-6">
      {/* Natural language input (collapsible) */}
      <div className="rounded border border-graphite/50 bg-void/50">
        <button
          onClick={() => form.setNlOpen(!form.nlOpen)}
          className="flex w-full items-center justify-between px-3 py-2 text-sm text-text-secondary hover:text-text-primary"
        >
          <span>{t("cosmicQueries.search.naturalLanguage")}</span>
          <span className="text-xs">{form.nlOpen ? "[-]" : "[+]"}</span>
        </button>
        {form.nlOpen && (
          <div className="border-t border-graphite/50 px-3 py-3">
            <NLQueryInput
              onParamsParsed={form.handleNLParamsParsed}
              isLLMAvailable={llmStatus.data?.available ?? false}
            />
          </div>
        )}
      </div>

      {/* Mode toggle */}
      <div className="flex gap-2">
        <button
          onClick={() => form.setMode("search")}
          className={`rounded px-3 py-1.5 text-sm font-medium transition-colors ${
            form.mode === "search"
              ? "bg-stellar/15 text-stellar"
              : "text-text-secondary hover:text-text-primary"
          }`}
        >
          {t("cosmicQueries.search.catalogSearch")}
        </button>
        <button
          onClick={() => form.setMode("crossmatch")}
          className={`rounded px-3 py-1.5 text-sm font-medium transition-colors ${
            form.mode === "crossmatch"
              ? "bg-stellar/15 text-stellar"
              : "text-text-secondary hover:text-text-primary"
          }`}
        >
          {t("cosmicQueries.search.crossMatch")}
        </button>
      </div>

      {/* Name resolver */}
      <NameResolver onResolved={form.handleNameResolved} />

      {/* Coordinates */}
      <CoordinateInput value={form.coords} onChange={(c) => { form.setCoords(c); form.setCoordsTouched(true); }} errors={form.errors} />

      {/* Catalog selector (search mode only) */}
      {form.mode === "search" && catalogsQuery.data && (
        <div>
          <p className="mb-2 text-sm font-medium text-text-secondary">{t("cosmicQueries.search.catalogs")}</p>
          <CatalogSelector
            catalogs={catalogsQuery.data.catalogs}
            selected={form.selectedCatalogs}
            onSelectionChange={form.setSelectedCatalogs}
          />
        </div>
      )}

      {/* Crossmatch options */}
      {form.mode === "crossmatch" && (
        <CrossmatchOptions opts={form.crossmatchOpts} onChange={form.setCrossmatchOpts} />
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
            max={form.maxLimit}
            step={10}
            value={form.limit}
            onChange={(e) => form.setLimit(Number(e.target.value))}
            className="w-48 accent-stellar"
          />
          <span className="font-data text-sm text-text-primary">{form.limit.toLocaleString()}</span>
        </div>
      </div>

      {/* Search button */}
      <div className="flex items-center gap-4">
        <Button onClick={handleSearch} disabled={form.isDisabled || isLoading} isLoading={isLoading}>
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
