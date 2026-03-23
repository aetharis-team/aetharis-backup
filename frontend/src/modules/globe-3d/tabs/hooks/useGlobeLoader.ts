import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useGenerateCZML, useTrackedCZML } from "../../hooks";

interface UseGlobeLoaderOptions {
  buildRequest: (cat: string) => Record<string, unknown>;
  onCzmlLoad: (data: Record<string, unknown>[]) => void;
  onEntitySelect: (noradId: number | null) => void;
  filters: {
    category: string;
    setCategory: (cat: string) => void;
    searchQuery: string;
    maxObjects: number;
    activeQuickFilter: string | null;
    setActiveQuickFilter: (f: string | null) => void;
  };
}

export interface GlobeLoaderState {
  objectCount: number | null;
  loadError: string | null;
  showPanel: boolean;
  setShowPanel: React.Dispatch<React.SetStateAction<boolean>>;
  handleLoadCategory: () => void;
  handleLoadTracked: () => void;
  handleQuickFilter: (cat: string) => void;
  handleSearch: () => void;
  isGenerating: boolean;
  isLoadingTracked: boolean;
}

export function useGlobeLoader({
  buildRequest,
  onCzmlLoad,
  onEntitySelect,
  filters,
}: UseGlobeLoaderOptions): GlobeLoaderState {
  const { t } = useTranslation("modules");
  const [objectCount, setObjectCount] = useState<number | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [showPanel, setShowPanel] = useState(true);

  const generateCZML = useGenerateCZML();
  const trackedCZML = useTrackedCZML();

  function handleLoadCategory() {
    setLoadError(null);
    filters.setActiveQuickFilter(null);
    generateCZML.mutate(
      buildRequest(filters.category) as Parameters<typeof generateCZML.mutate>[0],
      {
        onSuccess: (res) => { onCzmlLoad(res.czml); setObjectCount(res.object_count); },
        onError: () => { setLoadError(t("globe3d.globe.loadCategoryError")); },
      },
    );
  }

  function handleLoadTracked() {
    setLoadError(null);
    filters.setActiveQuickFilter(null);
    trackedCZML.mutate(undefined, {
      onSuccess: (res) => { onCzmlLoad(res.czml); setObjectCount(res.object_count); },
      onError: () => { setLoadError(t("globe3d.globe.loadTrackedError")); },
    });
  }

  function handleQuickFilter(cat: string) {
    if (filters.activeQuickFilter === cat) {
      filters.setActiveQuickFilter(null);
      return;
    }
    filters.setCategory(cat);
    filters.setActiveQuickFilter(cat);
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
    if (!filters.searchQuery.trim()) return;
    setLoadError(null);
    filters.setActiveQuickFilter(null);
    const noradId = parseInt(filters.searchQuery.trim(), 10);
    const req = isNaN(noradId)
      ? { category: filters.searchQuery.trim(), max_objects: filters.maxObjects }
      : { norad_ids: [noradId], max_objects: filters.maxObjects };
    generateCZML.mutate(req, {
      onSuccess: (res) => {
        onCzmlLoad(res.czml);
        setObjectCount(res.object_count);
        if (!isNaN(noradId)) onEntitySelect(noradId);
      },
      onError: () => { setLoadError(t("globe3d.globe.loadCategoryError")); },
    });
  }

  return {
    objectCount,
    loadError,
    showPanel,
    setShowPanel,
    handleLoadCategory,
    handleLoadTracked,
    handleQuickFilter,
    handleSearch,
    isGenerating: generateCZML.isPending,
    isLoadingTracked: trackedCZML.isPending,
  };
}
