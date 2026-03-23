import { useState, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { motion } from "motion/react";
import { PanelRightOpen, PanelRightClose } from "lucide-react";
import { Button } from "@/shared/components";
import CesiumGlobe from "../components/CesiumGlobe";
import CategorySelector from "../components/CategorySelector";
import OrbitalInfoPanel from "../components/OrbitalInfoPanel";
import VisibilityPanel from "../components/VisibilityPanel";
import { useGenerateCZML, useTrackedCZML, useOrbitalInfo, useGroundTrack } from "../hooks";
import type { CameraPosition } from "@/api/types";
import type { GroundTrackSettings } from "../types";

interface GlobeTabProps {
  czmlData: Record<string, unknown>[] | null;
  onCzmlLoad: (data: Record<string, unknown>[]) => void;
  cameraPosition: CameraPosition | null;
  onCameraChange: (pos: CameraPosition) => void;
  selectedNoradId: number | null;
  onEntitySelect: (noradId: number | null) => void;
  flyToVersion: number;
  onFlyTo: (pos: CameraPosition) => void;
}

const QUICK_FILTERS = [
  { category: "stations", labelKey: "globe3d.globe.quickISS" },
  { category: "gps-ops", labelKey: "globe3d.globe.quickGPS" },
  { category: "weather", labelKey: "globe3d.globe.quickWeather" },
] as const;

type AltitudePreset = "all" | "leo" | "meo" | "geo";
type ObjectType = "all" | "payload" | "debris" | "rocket_body";
type DataSource = "celestrak" | "spacetrack" | "custom";

export default function GlobeTab({
  czmlData,
  onCzmlLoad,
  cameraPosition,
  onCameraChange,
  selectedNoradId,
  onEntitySelect,
  flyToVersion,
  onFlyTo,
}: GlobeTabProps) {
  const { t } = useTranslation("modules");
  const [category, setCategory] = useState("stations");
  const [showPanel, setShowPanel] = useState(true);
  const [objectCount, setObjectCount] = useState<number | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [maxObjects, setMaxObjects] = useState(500);
  const [activeQuickFilter, setActiveQuickFilter] = useState<string | null>(null);
  const [altitudePreset, setAltitudePreset] = useState<AltitudePreset>("all");
  const [objectType, setObjectType] = useState<ObjectType>("all");
  const [dataSource, setDataSource] = useState<DataSource>("celestrak");
  const [searchQuery, setSearchQuery] = useState("");
  const [showOrbits, setShowOrbits] = useState(true);
  const [showLabels, setShowLabels] = useState(true);
  const [groundTrackSettings, setGroundTrackSettings] = useState<GroundTrackSettings>({
    showGroundTrack: false,
    show3DTrack: false,
    durationMinutes: 90,
    stepSeconds: 60,
  });

  const generateCZML = useGenerateCZML();
  const trackedCZML = useTrackedCZML();
  const orbitalInfo = useOrbitalInfo(selectedNoradId ?? 0, !!selectedNoradId);
  const groundTrack = useGroundTrack(
    selectedNoradId ?? 0,
    groundTrackSettings.durationMinutes,
    groundTrackSettings.stepSeconds,
    !!selectedNoradId && (groundTrackSettings.showGroundTrack || groundTrackSettings.show3DTrack),
  );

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

  function handleLoadCategory() {
    setLoadError(null);
    setActiveQuickFilter(null);
    generateCZML.mutate(
      buildRequest(category) as Parameters<typeof generateCZML.mutate>[0],
      {
        onSuccess: (res) => { onCzmlLoad(res.czml); setObjectCount(res.object_count); },
        onError: () => { setLoadError(t("globe3d.globe.loadCategoryError")); },
      },
    );
  }

  function handleLoadTracked() {
    setLoadError(null);
    setActiveQuickFilter(null);
    trackedCZML.mutate(undefined, {
      onSuccess: (res) => { onCzmlLoad(res.czml); setObjectCount(res.object_count); },
      onError: () => { setLoadError(t("globe3d.globe.loadTrackedError")); },
    });
  }

  function handleQuickFilter(cat: string) {
    if (activeQuickFilter === cat) {
      setActiveQuickFilter(null);
      return;
    }
    setCategory(cat);
    setActiveQuickFilter(cat);
    setLoadError(null);
    generateCZML.mutate(
      buildRequest(cat) as Parameters<typeof generateCZML.mutate>[0],
      {
        onSuccess: (res) => { onCzmlLoad(res.czml); setObjectCount(res.object_count); },
        onError: () => { setLoadError(t("globe3d.globe.loadCategoryError")); },
      },
    );
  }

  function handleSearch() {
    if (!searchQuery.trim()) return;
    setLoadError(null);
    setActiveQuickFilter(null);
    const noradId = parseInt(searchQuery.trim(), 10);
    const req = isNaN(noradId)
      ? { category: searchQuery.trim(), max_objects: maxObjects }
      : { norad_ids: [noradId], max_objects: maxObjects };
    generateCZML.mutate(req, {
      onSuccess: (res) => {
        onCzmlLoad(res.czml);
        setObjectCount(res.object_count);
        if (!isNaN(noradId)) onEntitySelect(noradId);
      },
      onError: () => { setLoadError(t("globe3d.globe.loadCategoryError")); },
    });
  }

  const handleResetView = useCallback(() => {
    onFlyTo({ longitude: 0, latitude: 20, height: 20_000_000 });
  }, [onFlyTo]);

  return (
    <div className="flex gap-4 h-[calc(100vh-15rem)] min-h-[400px]">
      <div className="relative flex-1 min-w-0">
        <CesiumGlobe
          czmlData={czmlData}
          cameraPosition={cameraPosition}
          onCameraChange={onCameraChange}
          onEntitySelect={onEntitySelect}
          showOrbits={showOrbits}
          showLabels={showLabels}
          flyToVersion={flyToVersion}
          groundTrackData={groundTrack.data}
          showGroundTrack={groundTrackSettings.showGroundTrack}
          show3DTrack={groundTrackSettings.show3DTrack}
        />
        <button
          onClick={() => setShowPanel((p) => !p)}
          className="absolute top-2 right-2 z-10 rounded-md bg-void/80 p-1.5 text-text-secondary hover:text-text-primary transition-colors"
        >
          {showPanel ? <PanelRightClose size={18} /> : <PanelRightOpen size={18} />}
        </button>
      </div>
      <motion.div
        animate={{ width: showPanel ? 288 : 0 }}
        transition={{ duration: 0.3, ease: "easeInOut" }}
        className="shrink-0 overflow-hidden"
      >
      <div className="w-72 space-y-3 overflow-y-auto text-sm h-full">
        {/* #122 Quick filters */}
        <div className="flex gap-1 flex-wrap">
          {QUICK_FILTERS.map((qf) => (
            <button
              key={qf.category}
              onClick={() => handleQuickFilter(qf.category)}
              disabled={generateCZML.isPending}
              className={`px-2 py-1 text-xs rounded-md border transition-colors ${
                activeQuickFilter === qf.category
                  ? "border-stellar bg-stellar/10 text-stellar"
                  : "border-graphite text-text-secondary hover:border-text-secondary"
              }`}
            >
              {t(qf.labelKey)}
            </button>
          ))}
        </div>

        {/* #118 Search */}
        <div className="flex gap-1">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
            placeholder={t("globe3d.globe.searchPlaceholder")}
            className="flex-1 min-w-0 rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
          />
        </div>

        {/* #115 Data source */}
        <div>
          <label htmlFor="data-source" className="block text-xs font-medium text-text-secondary mb-1">
            {t("globe3d.globe.dataSource")}
          </label>
          <select
            id="data-source"
            value={dataSource}
            onChange={(e) => setDataSource(e.target.value as DataSource)}
            className="w-full rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary focus:border-stellar focus:outline-none"
          >
            <option value="celestrak">{t("globe3d.globe.sourceCelestrak")}</option>
            <option value="spacetrack">{t("globe3d.globe.sourceSpacetrack")}</option>
            <option value="custom">{t("globe3d.globe.sourceCustom")}</option>
          </select>
          {dataSource === "spacetrack" && (
            <p className="text-xs text-amber-400 mt-1">{t("globe3d.globe.spacetrackCredentials")}</p>
          )}
        </div>

        <CategorySelector value={category} onChange={setCategory} />

        {/* #121 Object type filter */}
        <div>
          <label htmlFor="object-type" className="block text-xs font-medium text-text-secondary mb-1">
            {t("globe3d.globe.objectType")}
          </label>
          <select
            id="object-type"
            value={objectType}
            onChange={(e) => setObjectType(e.target.value as ObjectType)}
            className="w-full rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary focus:border-stellar focus:outline-none"
          >
            <option value="all">{t("globe3d.globe.typeAll")}</option>
            <option value="payload">{t("globe3d.globe.typePayload")}</option>
            <option value="debris">{t("globe3d.globe.typeDebris")}</option>
            <option value="rocket_body">{t("globe3d.globe.typeRocketBody")}</option>
          </select>
        </div>

        {/* #117 Altitude filter */}
        <div>
          <label htmlFor="altitude-filter" className="block text-xs font-medium text-text-secondary mb-1">
            {t("globe3d.globe.altitudeFilter")}
          </label>
          <select
            id="altitude-filter"
            value={altitudePreset}
            onChange={(e) => setAltitudePreset(e.target.value as AltitudePreset)}
            className="w-full rounded-md border border-graphite bg-void px-2 py-1.5 text-xs text-text-primary focus:border-stellar focus:outline-none"
          >
            <option value="all">{t("globe3d.globe.altitudeAll")}</option>
            <option value="leo">{t("globe3d.globe.altitudeLEO")}</option>
            <option value="meo">{t("globe3d.globe.altitudeMEO")}</option>
            <option value="geo">{t("globe3d.globe.altitudeGEO")}</option>
          </select>
        </div>

        {/* #116 Max objects */}
        <div>
          <label htmlFor="max-objects" className="block text-xs font-medium text-text-secondary mb-1">
            {t("globe3d.globe.maxObjects")} ({maxObjects})
          </label>
          <input
            id="max-objects"
            type="range"
            min={100}
            max={5000}
            step={100}
            value={maxObjects}
            onChange={(e) => setMaxObjects(Number(e.target.value))}
            className="w-full accent-stellar"
          />
        </div>

        <div className="flex gap-2">
          <Button onClick={handleLoadCategory} isLoading={generateCZML.isPending} className="flex-1">
            {t("globe3d.globe.loadCategory")}
          </Button>
          <Button variant="secondary" onClick={handleLoadTracked} isLoading={trackedCZML.isPending} className="flex-1">
            {t("globe3d.globe.loadTracked")}
          </Button>
        </div>

        {/* #119 Display options */}
        <div className="flex items-center gap-3 text-xs text-text-secondary">
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showOrbits} onChange={(e) => setShowOrbits(e.target.checked)} className="accent-stellar" />
            {t("globe3d.globe.showOrbits")}
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={showLabels} onChange={(e) => setShowLabels(e.target.checked)} className="accent-stellar" />
            {t("globe3d.globe.showLabels")}
          </label>
          <button onClick={handleResetView} className="ml-auto text-stellar hover:text-stellar/80 text-xs">
            {t("globe3d.globe.resetView")}
          </button>
        </div>

        {/* #91 Error feedback */}
        {loadError && (
          <div className="rounded-md bg-flare/10 border border-flare/30 px-3 py-2">
            <p className="text-xs text-flare">{loadError}</p>
          </div>
        )}

        {/* #120 + #123 Object count */}
        {objectCount !== null && (
          <div className="rounded-md bg-surface-secondary px-3 py-2">
            <p className="text-xs text-text-secondary">
              {t("globe3d.globe.objectsLoaded", { count: objectCount })}
            </p>
          </div>
        )}

        <OrbitalInfoPanel
          data={orbitalInfo.data}
          isLoading={orbitalInfo.isLoading && !!selectedNoradId}
          groundTrackSettings={selectedNoradId ? groundTrackSettings : undefined}
          onGroundTrackSettingsChange={selectedNoradId ? setGroundTrackSettings : undefined}
          groundTrackLoading={groundTrack.isLoading}
        />

        <VisibilityPanel noradId={selectedNoradId} />
      </div>
      </motion.div>
    </div>
  );
}
