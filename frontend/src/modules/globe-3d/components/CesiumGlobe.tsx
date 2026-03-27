import { useRef, useCallback, useEffect, useState, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { Viewer, CzmlDataSource, Entity, PolylineGraphics } from "resium";
import type { Viewer as CesiumViewer } from "cesium";
import {
  Ion,
  Cartesian3,
  Math as CesiumMath,
  Color,
  OpenStreetMapImageryProvider,
  ImageryLayer,
} from "cesium";
import "cesium/Build/Cesium/Widgets/widgets.css";
import type { CameraPosition, GroundTrackResponse } from "@/api/types";
import { updateEntityVisibility } from "../utils/cesiumUtils";

function isWebGLAvailable(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return !!(
      canvas.getContext("webgl") || canvas.getContext("experimental-webgl")
    );
  } catch {
    return false;
  }
}

const CESIUM_TOKEN = import.meta.env.VITE_CESIUM_ION_TOKEN as string | undefined;

if (CESIUM_TOKEN) {
  Ion.defaultAccessToken = CESIUM_TOKEN;
} else {
  // Override the default imagery factory to use OSM instead of Ion.
  // Without a token, Ion requests return HTML instead of JSON, crashing JSON.parse.
  // Resium 1.18.3 + Cesium 1.138 have a prop-passing incompatibility for baseLayer,
  // so we intercept at the source rather than relying on the prop.
  ImageryLayer.fromWorldImagery = () =>
    new ImageryLayer(
      new OpenStreetMapImageryProvider({ url: "https://tile.openstreetmap.org/" }),
    );
}

interface CesiumGlobeProps {
  czmlData?: Record<string, unknown>[] | null;
  cameraPosition?: CameraPosition | null;
  onCameraChange?: (pos: CameraPosition) => void;
  onEntitySelect?: (noradId: number | null) => void;
  showOrbits?: boolean;
  showLabels?: boolean;
  flyToVersion?: number;
  groundTrackData?: GroundTrackResponse | null;
  showGroundTrack?: boolean;
  show3DTrack?: boolean;
}

interface CesiumViewerRef {
  cesiumElement?: CesiumViewer;
}

export default function CesiumGlobe({
  czmlData,
  cameraPosition,
  onCameraChange,
  onEntitySelect,
  showOrbits = true,
  showLabels = true,
  flyToVersion,
  groundTrackData,
  showGroundTrack = false,
  show3DTrack = false,
}: CesiumGlobeProps) {
  const { t } = useTranslation("modules");
  const [webglError, setWebglError] = useState<boolean>(() => !isWebGLAvailable());
  const viewerRef = useRef<CesiumViewerRef>(null);

  // Capture initial camera position once -- camera is a Cesium constructor-only option.
  // Passing it as a dynamic React prop causes "Cannot set property camera of Viewer".
  const [initialCamera] = useState(
    () => cameraPosition
      ? { position: Cartesian3.fromDegrees(cameraPosition.longitude, cameraPosition.latitude, cameraPosition.height) }
      : undefined,
  );

  const handleCameraMoveEnd = useCallback(() => {
    const viewer = viewerRef.current?.cesiumElement;
    if (!viewer || !onCameraChange) return;
    const carto = viewer.camera.positionCartographic;
    onCameraChange({
      longitude: CesiumMath.toDegrees(carto.longitude),
      latitude: CesiumMath.toDegrees(carto.latitude),
      height: carto.height,
    });
  }, [onCameraChange]);

  useEffect(() => {
    if (webglError) return;

    let cancelled = false;
    let cleanupFn: (() => void) | undefined;

    const setup = () => {
      if (cancelled) return;
      const viewer = viewerRef.current?.cesiumElement;
      if (!viewer) {
        requestAnimationFrame(setup);
        return;
      }
      if (viewer.isDestroyed()) {
        setWebglError(true);
        return;
      }

      if (import.meta.env.DEV) {
        // dev: expose viewer for console debugging
        (window as unknown as Record<string, unknown>).__cesiumViewer = viewer; // Window n'est pas directement assignable à Record<string, unknown> -- passage par unknown comme pont de cast
      }

      viewer.camera.moveEnd.addEventListener(handleCameraMoveEnd);

      const handleEntitySelect = (entity: { id?: string } | undefined) => {
        if (!onEntitySelect) return;
        if (!entity?.id) {
          onEntitySelect(null);
          return;
        }
        // CZML entity IDs use "sat_<noradId>" format (e.g. "sat_25544")
        const raw = entity.id.startsWith("sat_") ? entity.id.slice(4) : entity.id;
        const parsed = parseInt(raw, 10);
        onEntitySelect(isNaN(parsed) ? null : parsed);
      };
      viewer.selectedEntityChanged.addEventListener(handleEntitySelect as never);

      // Pause rendering when tab is hidden (CesiumGS #11989)
      const handleVisibility = () => {
        if (viewer.isDestroyed()) return;
        if (document.visibilityState === "hidden") {
          viewer.clock.shouldAnimate = false;
        } else {
          viewer.clock.shouldAnimate = true;
          viewer.scene.requestRender();
        }
      };
      document.addEventListener("visibilitychange", handleVisibility);

      cleanupFn = () => {
        document.removeEventListener("visibilitychange", handleVisibility);
        if (!viewer.isDestroyed()) {
          viewer.camera.moveEnd.removeEventListener(handleCameraMoveEnd);
          viewer.selectedEntityChanged.removeEventListener(handleEntitySelect as never);
          // Release WebGL context before Resium destroys viewer (CesiumGS #11533)
          const gl =
            viewer.canvas.getContext("webgl2") ??
            viewer.canvas.getContext("webgl");
          gl?.getExtension("WEBGL_lose_context")?.loseContext();
        }
      };
    };

    setup();

    return () => {
      cancelled = true;
      cleanupFn?.();
    };
  }, [handleCameraMoveEnd, onEntitySelect, webglError]);

  // Fly camera to target position when flyToVersion changes (reset view, load saved view)
  const isFirstRender = useRef(true);
  useEffect(() => {
    if (isFirstRender.current) {
      isFirstRender.current = false;
      return;
    }
    if (!cameraPosition || !flyToVersion) return;
    const viewer = viewerRef.current?.cesiumElement;
    if (!viewer || viewer.isDestroyed()) return;
    viewer.camera.flyTo({
      destination: Cartesian3.fromDegrees(
        cameraPosition.longitude,
        cameraPosition.latitude,
        cameraPosition.height,
      ),
      duration: 1.5,
    });
  }, [flyToVersion]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const viewer = viewerRef.current?.cesiumElement;
    if (!viewer || viewer.isDestroyed()) return;
    updateEntityVisibility(viewer, showOrbits, showLabels);
  }, [showOrbits, showLabels, czmlData]);

  const groundTrackPositions = useMemo(() => {
    if (!groundTrackData?.points?.length) return null;
    // Cartesian3.fromDegreesArray takes [lon, lat, lon, lat, ...]
    const coords: number[] = [];
    for (const pt of groundTrackData.points) {
      coords.push(pt.lon, pt.lat);
    }
    return Cartesian3.fromDegreesArray(coords);
  }, [groundTrackData]);

  const groundTrack3DPositions = useMemo(() => {
    if (!groundTrackData?.points?.length) return null;
    // Cartesian3.fromDegreesArrayHeights takes [lon, lat, height, lon, lat, height, ...]
    const coords: number[] = [];
    for (const pt of groundTrackData.points) {
      coords.push(pt.lon, pt.lat, pt.alt_km * 1000);
    }
    return Cartesian3.fromDegreesArrayHeights(coords);
  }, [groundTrackData]);

  if (webglError) {
    return (
      <div data-testid="cesium-container" className="h-full w-full flex items-center justify-center bg-surface-secondary">
        <div data-testid="cesium-webgl-error" className="text-center space-y-2 p-6">
          <p className="text-text-primary font-medium">{t("globe3d.globe.webglUnavailable")}</p>
          <p className="text-text-secondary text-sm">{t("globe3d.globe.webglHint")}</p>
        </div>
      </div>
    );
  }

  return (
    <div data-testid="cesium-container" className="h-full w-full relative">
      {/* Cesium viewer configuration -- 4 fixes from troubleshooting research:
        * See: engineering/research/cesium-aladin-react-troubleshooting.md
        *
        * Fix 1 (2.3): visibilitychange listener pauses/resumes rendering (CesiumGS #11989)
        * Fix 2 (2.5): WebGL context release on unmount (CesiumGS #11533)
        * Fix 3 (2.1): full={false} prevents fullscreen takeover layout hijack
        * Fix 4 (4):   requestRenderMode pauses render loop when inactive
        */}
      <Viewer
        ref={viewerRef as React.RefObject<CesiumViewerRef & Record<string, unknown>>}
        full={false} // Fix 3: prevents absolute positioning that hijacks parent layout (2.1)
        style={{ width: "100%", height: "100%" }}
        requestRenderMode // Fix 4: pauses render loop when inactive to save resources (Section 4)
        maximumRenderTimeChange={Infinity}
        timeline={false}
        animation={false}
        homeButton={false}
        baseLayerPicker={false}
        navigationHelpButton={false}
        sceneModePicker={false}
        geocoder={false}
        {...(initialCamera ? { camera: initialCamera } : {})}
      >
        {czmlData && czmlData.length > 0 && (
          <CzmlDataSource data={czmlData} />
        )}
        {/* Camera fly-to is handled via useEffect + viewerRef for reliable re-triggering */}
        {showGroundTrack && groundTrackPositions && (
          <Entity id="ground-track-surface">
            <PolylineGraphics
              positions={groundTrackPositions}
              width={2}
              material={Color.CYAN.withAlpha(0.8)}
              clampToGround
            />
          </Entity>
        )}
        {show3DTrack && groundTrack3DPositions && (
          <Entity id="ground-track-3d">
            <PolylineGraphics
              positions={groundTrack3DPositions}
              width={1.5}
              material={Color.YELLOW.withAlpha(0.6)}
            />
          </Entity>
        )}
      </Viewer>
    </div>
  );
}
