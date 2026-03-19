import { useState, useRef, useCallback, useEffect } from "react";

interface StoredState {
  leftPercent: number;
}

function loadStored(storageKey: string, defaultPercent: number): StoredState {
  try {
    const raw = localStorage.getItem(storageKey);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<StoredState>;
      if (typeof parsed.leftPercent === "number") {
        return { leftPercent: Math.min(80, Math.max(20, parsed.leftPercent)) };
      }
    }
  } catch { /* localStorage unavailable */ }
  return { leftPercent: defaultPercent };
}

function saveStored(storageKey: string, state: StoredState) {
  try {
    localStorage.setItem(storageKey, JSON.stringify(state));
  } catch { /* harmless */ }
}

interface UseHorizontalResizeOptions {
  storageKey: string;
  defaultLeftPercent?: number;
  minLeftPx?: number;
  minRightPx?: number;
}

interface UseHorizontalResizeResult {
  leftPercent: number;
  handleDragStart: (e: React.MouseEvent) => void;
  handleDragDoubleClick: () => void;
}

export function useHorizontalResize({
  storageKey,
  defaultLeftPercent = 50,
  minLeftPx = 360,
  minRightPx = 360,
}: UseHorizontalResizeOptions): UseHorizontalResizeResult {
  const initial = useRef(loadStored(storageKey, defaultLeftPercent));
  const [leftPercent, setLeftPercent] = useState(initial.current.leftPercent);
  const containerRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    saveStored(storageKey, { leftPercent });
  }, [storageKey, leftPercent]);

  const handleDragStart = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      const container = (e.currentTarget as HTMLElement).parentElement;
      if (!container) return;
      containerRef.current = container;
      const startX = e.clientX;
      const startPercent = leftPercent;
      const containerWidth = container.getBoundingClientRect().width;

      const handleMove = (moveEvent: MouseEvent) => {
        const delta = moveEvent.clientX - startX;
        const deltaPercent = (delta / containerWidth) * 100;
        let newPercent = startPercent + deltaPercent;

        // Enforce min-width constraints
        const minLeftPercent = (minLeftPx / containerWidth) * 100;
        const maxLeftPercent = 100 - (minRightPx / containerWidth) * 100;
        newPercent = Math.min(maxLeftPercent, Math.max(minLeftPercent, newPercent));

        setLeftPercent(newPercent);
      };

      const handleUp = () => {
        containerRef.current = null;
        document.removeEventListener("mousemove", handleMove);
        document.removeEventListener("mouseup", handleUp);
      };

      document.addEventListener("mousemove", handleMove);
      document.addEventListener("mouseup", handleUp);
    },
    [leftPercent, minLeftPx, minRightPx],
  );

  const handleDragDoubleClick = useCallback(() => {
    setLeftPercent(defaultLeftPercent);
  }, [defaultLeftPercent]);

  return { leftPercent, handleDragStart, handleDragDoubleClick };
}
