import { useState, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { motion } from "motion/react";
import { PanelRightOpen, PanelRightClose } from "lucide-react";
import CesiumGlobe from "../components/CesiumGlobe";
import OrbitalInfoPanel from "../components/OrbitalInfoPanel";
import VisibilityPanel from "../components/VisibilityPanel";
import FilterPanel from "../components/FilterPanel";
import DisplayOptionsBar from "../components/DisplayOptionsBar";
import { useOrbitalInfo, useGroundTrack } from "../hooks";
import { useGlobeFilters } from "./hooks/useGlobeFilters";
import { useDisplayOptions } from "./hooks/useDisplayOptions";
import { useGlobeLoader } from "./hooks/useGlobeLoader";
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
  const filters = useGlobeFilters();
  const display = useDisplayOptions();
  const loader = useGlobeLoader({
    buildRequest: filters.buildRequest,
    onCzmlLoad,
    onEntitySelect,
    filters,
  });

  const [groundTrackSettings, setGroundTrackSettings] = useState<GroundTrackSettings>({
    showGroundTrack: false,
    show3DTrack: false,
    durationMinutes: 90,
    stepSeconds: 60,
  });

  const orbitalInfo = useOrbitalInfo(selectedNoradId ?? 0, !!selectedNoradId);
  const groundTrack = useGroundTrack(
    selectedNoradId ?? 0,
    groundTrackSettings.durationMinutes,
    groundTrackSettings.stepSeconds,
    !!selectedNoradId && (groundTrackSettings.showGroundTrack || groundTrackSettings.show3DTrack),
  );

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
          showOrbits={display.showOrbits}
          showLabels={display.showLabels}
          flyToVersion={flyToVersion}
          groundTrackData={groundTrack.data}
          showGroundTrack={groundTrackSettings.showGroundTrack}
          show3DTrack={groundTrackSettings.show3DTrack}
        />
        <button
          onClick={() => loader.setShowPanel((p) => !p)}
          className="absolute top-2 right-2 z-10 rounded-md bg-void/80 p-1.5 text-text-secondary hover:text-text-primary transition-colors"
        >
          {loader.showPanel ? <PanelRightClose size={18} /> : <PanelRightOpen size={18} />}
        </button>
      </div>
      <motion.div
        animate={{ width: loader.showPanel ? 288 : 0 }}
        transition={{ duration: 0.3, ease: "easeInOut" }}
        className="shrink-0 overflow-hidden"
      >
      <div className="w-72 space-y-3 overflow-y-auto text-sm h-full">
        <FilterPanel
          category={filters.category}
          setCategory={filters.setCategory}
          maxObjects={filters.maxObjects}
          setMaxObjects={filters.setMaxObjects}
          altitudePreset={filters.altitudePreset}
          setAltitudePreset={filters.setAltitudePreset}
          objectType={filters.objectType}
          setObjectType={filters.setObjectType}
          dataSource={filters.dataSource}
          setDataSource={filters.setDataSource}
          searchQuery={filters.searchQuery}
          setSearchQuery={filters.setSearchQuery}
          activeQuickFilter={filters.activeQuickFilter}
          handleQuickFilter={loader.handleQuickFilter}
          handleSearch={loader.handleSearch}
          handleLoadCategory={loader.handleLoadCategory}
          handleLoadTracked={loader.handleLoadTracked}
          isGenerating={loader.isGenerating}
          isLoadingTracked={loader.isLoadingTracked}
        />

        <DisplayOptionsBar
          showOrbits={display.showOrbits}
          showLabels={display.showLabels}
          onToggleOrbits={display.toggleOrbits}
          onToggleLabels={display.toggleLabels}
          onResetView={handleResetView}
        />

        {loader.loadError && (
          <div className="rounded-md bg-flare/10 border border-flare/30 px-3 py-2">
            <p className="text-xs text-flare">{loader.loadError}</p>
          </div>
        )}

        {loader.objectCount !== null && (
          <div className="rounded-md bg-surface-secondary px-3 py-2">
            <p className="text-xs text-text-secondary">
              {t("globe3d.globe.objectsLoaded", { count: loader.objectCount })}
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
