import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Tabs } from "@/shared/components";
import GlobeTab from "./tabs/GlobeTab";
import TrackedTab from "./tabs/TrackedTab";
import ViewsTab from "./tabs/ViewsTab";
import type { CameraPosition, SavedViewResponse } from "@/api/types";
import type { TabId } from "./types";

export default function Globe3DPage() {
  const { t } = useTranslation("modules");
  const [activeTab, setActiveTab] = useState<TabId>("globe");
  const [cameraPosition, setCameraPosition] = useState<CameraPosition | null>(null);
  const [czmlData, setCzmlData] = useState<Record<string, unknown>[] | null>(null);
  const [selectedNoradId, setSelectedNoradId] = useState<number | null>(null);
  const [flyToVersion, setFlyToVersion] = useState(0);

  function handleFlyTo(pos: CameraPosition) {
    setCameraPosition(pos);
    setFlyToVersion((v) => v + 1);
  }

  const tabs = [
    { id: "globe" as const, label: t("globe3d.tabs.globe") },
    { id: "tracked" as const, label: t("globe3d.tabs.tracked") },
    { id: "views" as const, label: t("globe3d.tabs.views") },
  ];

  function handleLoadView(view: SavedViewResponse) {
    handleFlyTo(view.camera_position as CameraPosition);
    setActiveTab("globe");
  }

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">{t("globe3d.title")}</h2>
      <Tabs tabs={tabs} activeId={activeTab} onChange={(id) => setActiveTab(id as TabId)} />
      <div className="mt-4">
        {activeTab === "globe" && (
          <GlobeTab
            czmlData={czmlData}
            onCzmlLoad={setCzmlData}
            cameraPosition={cameraPosition}
            onCameraChange={setCameraPosition}
            selectedNoradId={selectedNoradId}
            onEntitySelect={setSelectedNoradId}
            flyToVersion={flyToVersion}
            onFlyTo={handleFlyTo}
          />
        )}
        {activeTab === "tracked" && <TrackedTab />}
        {activeTab === "views" && (
          <ViewsTab
            cameraPosition={cameraPosition}
            onLoadView={handleLoadView}
          />
        )}
      </div>
    </div>
  );
}
