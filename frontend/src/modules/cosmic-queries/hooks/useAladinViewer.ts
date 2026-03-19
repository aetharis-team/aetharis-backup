import { useRef, useState, useEffect, useCallback } from "react";
import type { AladinInstance } from "aladin-lite";
import type { ProjectionId, SurveyId } from "../types";

type AladinStatus = "idle" | "loading" | "ready" | "error" | "no-webgl2";

interface UseAladinViewerOptions {
  containerRef: React.RefObject<HTMLDivElement | null>;
  ra: number;
  dec: number;
  fov?: number;
  survey: SurveyId;
  projection?: ProjectionId;
  showGrid?: boolean;
}

interface UseAladinViewerReturn {
  aladinRef: React.RefObject<AladinInstance | null>;
  status: AladinStatus;
  error: string | null;
  gotoRaDec: (ra: number, dec: number) => void;
  setFov: (fov: number) => void;
}

// Module-level cache to avoid double-init in React StrictMode
let initPromise: Promise<typeof import("aladin-lite")["default"]> | null = null;

function getAladinInit(): Promise<typeof import("aladin-lite")["default"]> {
  if (!initPromise) {
    initPromise = import("aladin-lite").then((mod) => {
      const A = mod.default;
      return A.init.then(() => A);
    });
  }
  return initPromise;
}

export function useAladinViewer({
  containerRef,
  ra,
  dec,
  fov = 0.5,
  survey,
  projection,
  showGrid,
}: UseAladinViewerOptions): UseAladinViewerReturn {
  const aladinRef = useRef<AladinInstance | null>(null);
  const [status, setStatus] = useState<AladinStatus>("idle");
  const [error, setError] = useState<string | null>(null);

  // Capture initial values via refs so the init effect is not reactive to prop changes
  const initRaRef = useRef(ra);
  const initDecRef = useRef(dec);
  const initFovRef = useRef(fov);
  const initSurveyRef = useRef(survey);

  // Init Aladin once when container is available
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let cancelled = false;

    // Detect WebGL2 support before attempting init
    const testCanvas = document.createElement("canvas");
    const webgl2 = testCanvas.getContext("webgl2");
    if (!webgl2) {
      setStatus("no-webgl2");
      return;
    }

    setStatus("loading");
    setError(null);

    getAladinInit()
      .then((A) => {
        if (cancelled || !containerRef.current) return;

        const instance = A.aladin(containerRef.current, {
          target: `${initRaRef.current} ${initDecRef.current}`,
          fov: initFovRef.current,
          survey: initSurveyRef.current,
          showReticle: true,
          showContextMenu: false,
          showZoomControl: false,
          showSettingsControl: false,
          showShareControl: false,
          showSimbadPointerControl: false,
          showCooGridControl: false,
        });

        aladinRef.current = instance;
        setStatus("ready");
      })
      .catch((err) => {
        if (cancelled) return;
        setStatus("error");
        setError(err instanceof Error ? err.message : String(err));
      });

    return () => {
      cancelled = true;
      // Aladin v3 has no destroy() -- clean up container children
      if (container) {
        while (container.firstChild) {
          container.removeChild(container.firstChild);
        }
      }
      aladinRef.current = null;
    };
  }, [containerRef]);

  // Re-center when ra/dec change after init (e.g. new query)
  const didInitRef = useRef(false);
  useEffect(() => {
    if (status !== "ready" || !aladinRef.current) return;
    if (!didInitRef.current) {
      didInitRef.current = true;
      return;
    }
    aladinRef.current.gotoRaDec(ra, dec);
  }, [ra, dec, status]);

  // Sync survey changes
  useEffect(() => {
    if (status !== "ready" || !aladinRef.current) return;
    aladinRef.current.setBaseImageLayer(survey);
  }, [survey, status]);

  // Sync projection changes
  useEffect(() => {
    if (status !== "ready" || !aladinRef.current || !projection) return;
    try {
      aladinRef.current.setProjection(projection);
    } catch (err) {
      console.warn("[AladinViewer] setProjection failed:", err);
    }
  }, [projection, status]);

  // Sync grid toggle
  useEffect(() => {
    if (status !== "ready" || !aladinRef.current || showGrid === undefined) return;
    try {
      aladinRef.current.setCooGrid({ enabled: showGrid, color: "rgba(255,255,255,0.3)" });
    } catch (err) {
      console.warn("[AladinViewer] setCooGrid failed:", err);
    }
  }, [showGrid, status]);

  const gotoRaDec = useCallback((targetRa: number, targetDec: number) => {
    aladinRef.current?.gotoRaDec(targetRa, targetDec);
  }, []);

  const setFovFn = useCallback((newFov: number) => {
    aladinRef.current?.setFoV(newFov);
  }, []);

  return { aladinRef, status, error, gotoRaDec, setFov: setFovFn };
}
