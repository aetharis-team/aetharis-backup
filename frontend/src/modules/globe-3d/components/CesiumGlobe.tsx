import { useRef, useCallback, useEffect, useState } from "react";
import { Viewer, CzmlDataSource } from "resium";
import type { Viewer as CesiumViewer } from "cesium";
import {
  Ion,
  Cartesian3,
  Math as CesiumMath,
  OpenStreetMapImageryProvider,
  ImageryLayer,
} from "cesium";
import "cesium/Build/Cesium/Widgets/widgets.css";
import type { CameraPosition } from "../types";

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
}

interface CesiumViewerRef {
  cesiumElement?: CesiumViewer;
}

export default function CesiumGlobe({
  czmlData,
  cameraPosition,
  onCameraChange,
  onEntitySelect,
}: CesiumGlobeProps) {
  const [webglError, setWebglError] = useState<boolean>(() => !isWebGLAvailable());
  const viewerRef = useRef<CesiumViewerRef>(null);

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
    const viewer = viewerRef.current?.cesiumElement;
    if (!viewer) return;

    if (viewer.isDestroyed()) {
      setWebglError(true);
      return;
    }

    viewer.camera.moveEnd.addEventListener(handleCameraMoveEnd);

    const handleEntitySelect = (entity: { id?: string } | undefined) => {
      if (!onEntitySelect) return;
      if (!entity?.id) {
        onEntitySelect(null);
        return;
      }
      const parsed = parseInt(entity.id, 10);
      onEntitySelect(isNaN(parsed) ? null : parsed);
    };
    viewer.selectedEntityChanged.addEventListener(handleEntitySelect as never);

    return () => {
      viewer.camera.moveEnd.removeEventListener(handleCameraMoveEnd);
      viewer.selectedEntityChanged.removeEventListener(handleEntitySelect as never);
    };
  }, [handleCameraMoveEnd, onEntitySelect, webglError]);

  const defaultPosition = cameraPosition
    ? Cartesian3.fromDegrees(
        cameraPosition.longitude,
        cameraPosition.latitude,
        cameraPosition.height,
      )
    : undefined;

  if (webglError) {
    return (
      <div data-testid="cesium-container" className="h-full w-full flex items-center justify-center bg-surface-secondary">
        <div data-testid="cesium-webgl-error" className="text-center space-y-2 p-6">
          <p className="text-text-primary font-medium">3D globe unavailable</p> {/* TODO: i18n */}
          <p className="text-text-secondary text-sm">WebGL is not supported or disabled in this browser.</p> {/* TODO: i18n */}
        </div>
      </div>
    );
  }

  return (
    <div data-testid="cesium-container" className="h-full w-full relative">
      <Viewer
        ref={viewerRef as React.RefObject<CesiumViewerRef & Record<string, unknown>>}
        full
        timeline={false}
        animation={false}
        homeButton={false}
        baseLayerPicker={false}
        navigationHelpButton={false}
        sceneModePicker={false}
        geocoder={false}
        {...(defaultPosition ? { camera: { position: defaultPosition } } : {})}
      >
        {czmlData && czmlData.length > 0 && (
          <CzmlDataSource data={czmlData} />
        )}
      </Viewer>
    </div>
  );
}
