import { useState, useCallback, useEffect } from "react";
import { defaultCrossmatchOptions, crossmatchCatalogLabels } from "../../types";
import type { CrossmatchParams, CrossmatchOpts, QueryParams } from "../../types";
import type { InterpretQueryResponse } from "@/api/types";

type SearchMode = "search" | "crossmatch";

interface Coords {
  ra: number;
  dec: number;
  radius: number;
}

interface SearchFormParams {
  loadedParams?: Record<string, unknown> | null;
  onParamsConsumed?: () => void;
  t: (key: string) => string;
}

interface SearchFormReturn {
  mode: SearchMode;
  setMode: React.Dispatch<React.SetStateAction<SearchMode>>;
  coords: Coords;
  setCoords: React.Dispatch<React.SetStateAction<Coords>>;
  coordsTouched: boolean;
  setCoordsTouched: React.Dispatch<React.SetStateAction<boolean>>;
  selectedCatalogs: string[];
  setSelectedCatalogs: React.Dispatch<React.SetStateAction<string[]>>;
  crossmatchOpts: CrossmatchOpts;
  setCrossmatchOpts: React.Dispatch<React.SetStateAction<CrossmatchOpts>>;
  limit: number;
  setLimit: React.Dispatch<React.SetStateAction<number>>;
  errors: Record<string, string>;
  nlOpen: boolean;
  setNlOpen: React.Dispatch<React.SetStateAction<boolean>>;
  queryParams: QueryParams;
  crossmatchParams: CrossmatchParams;
  maxLimit: number;
  isDisabled: boolean;
  validate: () => boolean;
  handleNameResolved: (ra: number, dec: number) => void;
  handleNLParamsParsed: (response: InterpretQueryResponse) => void;
}

export type { SearchMode, SearchFormParams, SearchFormReturn };

export function useSearchForm({
  loadedParams,
  onParamsConsumed,
  t,
}: SearchFormParams): SearchFormReturn {
  const [mode, setMode] = useState<SearchMode>("search");
  const [coords, setCoords] = useState<Coords>({ ra: 0, dec: 0, radius: 0.1 });
  const [selectedCatalogs, setSelectedCatalogs] = useState<string[]>(["gaia"]);
  const [crossmatchOpts, setCrossmatchOpts] = useState<CrossmatchOpts>(defaultCrossmatchOptions);
  const [limit, setLimit] = useState(500);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [coordsTouched, setCoordsTouched] = useState(false);
  const [nlOpen, setNlOpen] = useState(false);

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

  const maxLimit = mode === "crossmatch" ? 5000 : 10000;

  const queryParams: QueryParams = {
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

  const validate = useCallback(() => {
    const errs: Record<string, string> = {};
    if (coords.ra < 0 || coords.ra > 360) errs.ra = t("cosmicQueries.search.raError");
    if (coords.dec < -90 || coords.dec > 90) errs.dec = t("cosmicQueries.search.decError");
    if (coords.radius < 0.001 || coords.radius > 5) errs.radius = t("cosmicQueries.search.radiusError");
    setErrors(errs);
    return Object.keys(errs).length === 0;
  }, [coords, t]);

  const handleNameResolved = useCallback((ra: number, dec: number) => {
    setCoords((c) => ({ ...c, ra, dec }));
    setCoordsTouched(true);
  }, []);

  const isDisabled = !coordsTouched;

  return {
    mode,
    setMode,
    coords,
    setCoords,
    coordsTouched,
    setCoordsTouched,
    selectedCatalogs,
    setSelectedCatalogs,
    crossmatchOpts,
    setCrossmatchOpts,
    limit,
    setLimit,
    errors,
    nlOpen,
    setNlOpen,
    queryParams,
    crossmatchParams,
    maxLimit,
    isDisabled,
    validate,
    handleNameResolved,
    handleNLParamsParsed,
  };
}
