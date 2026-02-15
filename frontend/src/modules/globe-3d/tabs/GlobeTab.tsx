import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import CesiumGlobe from "../components/CesiumGlobe";
import CategorySelector from "../components/CategorySelector";
import OrbitalInfoPanel from "../components/OrbitalInfoPanel";
import { useGenerateCZML, useTrackedCZML, useOrbitalInfo } from "../api";
import type { CameraPosition } from "../types";

interface GlobeTabProps {
  czmlData: Record<string, unknown>[] | null;
  onCzmlLoad: (data: Record<string, unknown>[]) => void;
  cameraPosition: CameraPosition | null;
  onCameraChange: (pos: CameraPosition) => void;
  selectedNoradId: number | null;
  onEntitySelect: (noradId: number | null) => void;
}

export default function GlobeTab({
  czmlData,
  onCzmlLoad,
  cameraPosition,
  onCameraChange,
  selectedNoradId,
  onEntitySelect,
}: GlobeTabProps) {
  const { t } = useTranslation("modules");
  const [category, setCategory] = useState("stations");

  const generateCZML = useGenerateCZML();
  const trackedCZML = useTrackedCZML();
  const orbitalInfo = useOrbitalInfo(selectedNoradId ?? 0, !!selectedNoradId);

  function handleLoadCategory() {
    generateCZML.mutate(
      { category },
      { onSuccess: (res) => onCzmlLoad(res.czml) },
    );
  }

  function handleLoadTracked() {
    trackedCZML.mutate(undefined, {
      onSuccess: (res) => onCzmlLoad(res.czml),
    });
  }

  return (
    <div className="flex gap-4 h-[600px]">
      <div className="flex-1 min-w-0">
        <CesiumGlobe
          czmlData={czmlData}
          cameraPosition={cameraPosition}
          onCameraChange={onCameraChange}
          onEntitySelect={onEntitySelect}
        />
      </div>
      <div className="w-64 shrink-0 space-y-4 overflow-y-auto">
        <CategorySelector value={category} onChange={setCategory} />
        <Button
          onClick={handleLoadCategory}
          isLoading={generateCZML.isPending}
          className="w-full"
        >
          {t("globe3d.globe.loadCategory")}
        </Button>
        <Button
          variant="secondary"
          onClick={handleLoadTracked}
          isLoading={trackedCZML.isPending}
          className="w-full"
        >
          {t("globe3d.globe.loadTracked")}
        </Button>
        <OrbitalInfoPanel
          data={orbitalInfo.data}
          isLoading={orbitalInfo.isLoading && !!selectedNoradId}
        />
      </div>
    </div>
  );
}
