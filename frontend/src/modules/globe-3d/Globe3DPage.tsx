import { useState } from "react";
import { Tabs } from "@/shared/components";
import GlobeTab from "./tabs/GlobeTab";
import TrackedTab from "./tabs/TrackedTab";
import ViewsTab from "./tabs/ViewsTab";
import type { TabId, CameraPosition, SavedViewResponse } from "./types";

const TABS = [
  { id: "globe" as const, label: "Globe" },
  { id: "tracked" as const, label: "Tracked" },
  { id: "views" as const, label: "Views" },
];

export default function Globe3DPage() {
  const [activeTab, setActiveTab] = useState<TabId>("globe");
  const [cameraPosition, setCameraPosition] = useState<CameraPosition | null>(null);
  const [czmlData, setCzmlData] = useState<Record<string, unknown>[] | null>(null);
  const [selectedNoradId, setSelectedNoradId] = useState<number | null>(null);

  function handleLoadView(view: SavedViewResponse) {
    setCameraPosition(view.camera_position);
    setActiveTab("globe");
  }

  return (
    <div className="space-y-6">
      <h2 className="font-display text-xl font-semibold text-text-primary">Globe 3D</h2>
      <Tabs tabs={TABS} activeId={activeTab} onChange={(id) => setActiveTab(id as TabId)} />
      <div className="mt-4">
        {activeTab === "globe" && (
          <GlobeTab
            czmlData={czmlData}
            onCzmlLoad={setCzmlData}
            cameraPosition={cameraPosition}
            onCameraChange={setCameraPosition}
            selectedNoradId={selectedNoradId}
            onEntitySelect={setSelectedNoradId}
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
