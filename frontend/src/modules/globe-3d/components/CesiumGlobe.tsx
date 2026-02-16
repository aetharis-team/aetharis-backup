import { useRef, useCallback, useEffect } from "react";
import { Viewer, CzmlDataSource } from "resium";
import {
  Ion,
  Cartesian3,
  Math as CesiumMath,
  OpenStreetMapImageryProvider,
  ImageryLayer,
} from "cesium";
import "cesium/Build/Cesium/Widgets/widgets.css";
import type { CameraPosition } from "../types";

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

export default function CesiumGlobe({
  czmlData,
  cameraPosition,
  onCameraChange,
  onEntitySelect,
}: CesiumGlobeProps) {
  const viewerRef = useRef<{ cesiumElement?: { camera: unknown; selectedEntityChanged: unknown } } | null>(null);

  const handleCameraMoveEnd = useCallback(() => {
    const viewer = viewerRef.current?.cesiumElement as
      | { camera: { positionCartographic: { longitude: number; latitude: number; height: number } } }
      | undefined;
    if (!viewer || !onCameraChange) return;
    const carto = viewer.camera.positionCartographic;
    onCameraChange({
      longitude: CesiumMath.toDegrees(carto.longitude),
      latitude: CesiumMath.toDegrees(carto.latitude),
      height: carto.height,
    });
  }, [onCameraChange]);

  useEffect(() => {
    const viewer = viewerRef.current?.cesiumElement as
      | {
          camera: { moveEnd: { addEventListener: (fn: () => void) => void; removeEventListener: (fn: () => void) => void } };
          selectedEntityChanged: { addEventListener: (fn: (entity: { id?: string } | undefined) => void) => void; removeEventListener: (fn: (entity: { id?: string } | undefined) => void) => void };
        }
      | undefined;
    if (!viewer) return;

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
    viewer.selectedEntityChanged.addEventListener(handleEntitySelect);

    return () => {
      viewer.camera.moveEnd.removeEventListener(handleCameraMoveEnd);
      viewer.selectedEntityChanged.removeEventListener(handleEntitySelect);
    };
  }, [handleCameraMoveEnd, onEntitySelect]);

  const defaultPosition = cameraPosition
    ? Cartesian3.fromDegrees(
        cameraPosition.longitude,
        cameraPosition.latitude,
        cameraPosition.height,
      )
    : undefined;

  return (
    <div data-testid="cesium-container" className="h-full w-full">
      <Viewer
        ref={viewerRef as never}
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
