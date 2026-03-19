import { create } from "zustand";

interface CosmicSelectionState {
  focusedSourceId: string | null;
  selectedSourceIds: Record<string, true>;

  focusSource: (id: string | null) => void;
  selectSources: (ids: string[]) => void;
  clearSelection: () => void;
}

export const useCosmicSelectionStore = create<CosmicSelectionState>()((set) => ({
  focusedSourceId: null,
  selectedSourceIds: {},

  focusSource: (id) => set({ focusedSourceId: id }),

  selectSources: (ids) =>
    set({
      selectedSourceIds: Object.fromEntries(ids.map((id) => [id, true as const])),
    }),

  clearSelection: () => set({ selectedSourceIds: {} }),
}));

// Derived selectors -- subscribe to minimal slices
export const useIsSelectionActive = () =>
  useCosmicSelectionStore((s) => Object.keys(s.selectedSourceIds).length > 0);

export const useSelectedCount = () =>
  useCosmicSelectionStore((s) => Object.keys(s.selectedSourceIds).length);

export const useIsSourceSelected = (id: string) =>
  useCosmicSelectionStore((s) => id in s.selectedSourceIds);
