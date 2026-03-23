import { useState, useCallback } from "react";

export interface DisplayOptionsState {
  showOrbits: boolean;
  showLabels: boolean;
  toggleOrbits: (checked: boolean) => void;
  toggleLabels: (checked: boolean) => void;
}

export function useDisplayOptions(): DisplayOptionsState {
  const [showOrbits, setShowOrbits] = useState(true);
  const [showLabels, setShowLabels] = useState(true);

  const toggleOrbits = useCallback((checked: boolean) => {
    setShowOrbits(checked);
  }, []);

  const toggleLabels = useCallback((checked: boolean) => {
    setShowLabels(checked);
  }, []);

  return { showOrbits, showLabels, toggleOrbits, toggleLabels };
}
