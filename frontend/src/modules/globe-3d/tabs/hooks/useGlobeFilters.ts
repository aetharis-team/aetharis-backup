import { useState, useCallback } from "react";

export type AltitudePreset = "all" | "leo" | "meo" | "geo";
export type ObjectType = "all" | "payload" | "debris" | "rocket_body";
export type DataSource = "celestrak" | "spacetrack" | "custom";

export const QUICK_FILTERS = [
  { category: "stations", labelKey: "globe3d.globe.quickISS" },
  { category: "gps-ops", labelKey: "globe3d.globe.quickGPS" },
  { category: "weather", labelKey: "globe3d.globe.quickWeather" },
] as const;

export interface GlobeFiltersState {
  category: string;
  setCategory: (cat: string) => void;
  maxObjects: number;
  setMaxObjects: (n: number) => void;
  altitudePreset: AltitudePreset;
  setAltitudePreset: (p: AltitudePreset) => void;
  objectType: ObjectType;
  setObjectType: (t: ObjectType) => void;
  dataSource: DataSource;
  setDataSource: (s: DataSource) => void;
  searchQuery: string;
  setSearchQuery: (q: string) => void;
  activeQuickFilter: string | null;
  setActiveQuickFilter: (f: string | null) => void;
  buildRequest: (cat: string) => Record<string, unknown>;
}

export function useGlobeFilters(): GlobeFiltersState {
  const [category, setCategory] = useState("stations");
  const [maxObjects, setMaxObjects] = useState(500);
  const [altitudePreset, setAltitudePreset] = useState<AltitudePreset>("all");
  const [objectType, setObjectType] = useState<ObjectType>("all");
  const [dataSource, setDataSource] = useState<DataSource>("celestrak");
  const [searchQuery, setSearchQuery] = useState("");
  const [activeQuickFilter, setActiveQuickFilter] = useState<string | null>(null);

  const buildRequest = useCallback((cat: string) => {
    const req: Record<string, unknown> = {
      category: cat,
      max_objects: maxObjects,
      source: dataSource,
    };
    if (objectType !== "all") req.object_type = objectType;
    if (altitudePreset === "leo") { req.altitude_min = 0; req.altitude_max = 2000; }
    else if (altitudePreset === "meo") { req.altitude_min = 2000; req.altitude_max = 35786; }
    else if (altitudePreset === "geo") { req.altitude_min = 35000; req.altitude_max = 36500; }
    return req;
  }, [maxObjects, dataSource, objectType, altitudePreset]);

  return {
    category,
    setCategory,
    maxObjects,
    setMaxObjects,
    altitudePreset,
    setAltitudePreset,
    objectType,
    setObjectType,
    dataSource,
    setDataSource,
    searchQuery,
    setSearchQuery,
    activeQuickFilter,
    setActiveQuickFilter,
    buildRequest,
  };
}
