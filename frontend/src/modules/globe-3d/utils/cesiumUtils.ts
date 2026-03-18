import type { Viewer as CesiumViewer } from "cesium";
import { ConstantProperty } from "cesium";

/** Update entity visibility (imperative Cesium API -- no declarative alternative). */
export function updateEntityVisibility(
  viewer: CesiumViewer,
  showOrbits: boolean,
  showLabels: boolean,
): void {
  const entities = viewer.entities.values;
  for (const entity of entities) {
    if (entity.path) entity.path.show = new ConstantProperty(showOrbits);
    if (entity.label) entity.label.show = new ConstantProperty(showLabels);
  }
  viewer.scene.requestRender();
}
