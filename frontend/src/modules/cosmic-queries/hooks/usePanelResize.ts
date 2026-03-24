import { useState, useRef, useCallback, useEffect } from "react";

interface StoredState {
  isOpen: boolean;
  height: number;
}

function loadStoredState(storageKey: string, defaultHeight: number, min: number, max: number): StoredState {
  try {
    const raw = localStorage.getItem(storageKey);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<StoredState>;
      return {
        isOpen: typeof parsed.isOpen === "boolean" ? parsed.isOpen : false,
        height: typeof parsed.height === "number"
          ? Math.min(max, Math.max(min, parsed.height))
          : defaultHeight,
      };
    }
  } catch { /* localStorage may be unavailable -- fall back to defaults */ }
  return { isOpen: false, height: defaultHeight };
}

function saveStoredState(storageKey: string, state: StoredState) {
  try {
    localStorage.setItem(storageKey, JSON.stringify(state));
  } catch { /* localStorage may be unavailable -- state not persisted, harmless */ }
}

interface UsePanelResizeOptions {
  storageKey: string;
  defaultHeight: number;
  min: number;
  max: number;
}

interface UsePanelResizeResult {
  isOpen: boolean;
  height: number;
  hasOpened: boolean;
  handleToggle: () => void;
  handleDragStart: (e: React.MouseEvent) => void;
  handleDragDoubleClick: () => void;
}

export function usePanelResize({ storageKey, defaultHeight, min, max }: UsePanelResizeOptions): UsePanelResizeResult {
  const [{ isOpen: initialIsOpen, height: initialHeight }] = useState(() => loadStoredState(storageKey, defaultHeight, min, max));
  const [isOpen, setIsOpen] = useState(initialIsOpen);
  const [height, setHeight] = useState(initialHeight);
  const [hasOpened, setHasOpened] = useState(false);

  const dragRef = useRef<{ startY: number; startHeight: number } | null>(null);

  // Track if panel has ever been opened (for lazy loading)
  useEffect(() => {
    if (isOpen && !hasOpened) {
      setHasOpened(true);
    }
  }, [isOpen, hasOpened]);

  // Persist open/height state
  useEffect(() => {
    saveStoredState(storageKey, { isOpen, height });
  }, [storageKey, isOpen, height]);

  const handleToggle = useCallback(() => {
    setIsOpen((prev) => !prev);
  }, []);

  const handleDragStart = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      dragRef.current = { startY: e.clientY, startHeight: height };

      const handleDragMove = (moveEvent: MouseEvent) => {
        if (!dragRef.current) return;
        const delta = moveEvent.clientY - dragRef.current.startY;
        const newHeight = Math.min(max, Math.max(min, dragRef.current.startHeight + delta));
        setHeight(newHeight);
      };

      const handleDragEnd = () => {
        dragRef.current = null;
        document.removeEventListener("mousemove", handleDragMove);
        document.removeEventListener("mouseup", handleDragEnd);
      };

      document.addEventListener("mousemove", handleDragMove);
      document.addEventListener("mouseup", handleDragEnd);
    },
    [height, min, max],
  );

  const handleDragDoubleClick = useCallback(() => {
    setHeight(defaultHeight);
  }, [defaultHeight]);

  return { isOpen, height, hasOpened, handleToggle, handleDragStart, handleDragDoubleClick };
}
