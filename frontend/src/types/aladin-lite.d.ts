declare module "aladin-lite" {
  export interface AladinOptions {
    target?: string;
    fov?: number;
    survey?: string;
    cooFrame?: "equatorial" | "galactic" | "ICRSd";
    showReticle?: boolean;
    showContextMenu?: boolean;
    showCooGrid?: boolean;
    showCooGridControl?: boolean;
    showSimbadPointerControl?: boolean;
    showShareControl?: boolean;
    showSettingsControl?: boolean;
    showZoomControl?: boolean;
    fullScreen?: boolean;
    backgroundColor?: string;
    projection?: string;
  }

  export interface AladinSource {
    ra: number;
    dec: number;
    data: Record<string, unknown>;
    select(): void;
    deselect(): void;
  }

  export interface AladinCatalogOptions {
    color?: string;
    sourceSize?: number;
    shape?: string;
    onClick?: "showTable" | "showPopup" | ((source: AladinSource) => void);
    hoverColor?: string;
    limit?: number;
    name?: string;
  }

  export interface AladinCatalog {
    addSources(sources: AladinSource[]): void;
    removeAll(): void;
    remove(source: AladinSource): void;
    sources: AladinSource[];
  }

  export type AladinEvent =
    | "objectClicked"
    | "objectHovered"
    | "objectHoveredStop"
    | "positionChanged"
    | "zoomChanged"
    | "click"
    | "rightClickMove"
    | "resizeChanged"
    | "layerChanged"
    | "projectionChanged";

  export interface AladinInstance {
    addCatalog(catalog: AladinCatalog): void;
    gotoRaDec(ra: number, dec: number): void;
    setFoV(fov: number): void;
    getFov(): [number, number];
    getRaDec(): [number, number];
    setBaseImageLayer(surveyId: string): void;
    getBaseImageLayer(): unknown;
    on(event: "objectClicked", callback: (object: AladinSource | null, xy: { x: number; y: number }) => void): void;
    on(event: "objectHovered", callback: (object: AladinSource | null, xy: { x: number; y: number }) => void): void;
    on(event: "positionChanged", callback: (position: { ra: number; dec: number }) => void): void;
    on(event: "zoomChanged", callback: () => void): void;
    on(event: string, callback: (...args: unknown[]) => void): void;
    off(event: "objectClicked", callback: (object: AladinSource | null, xy: { x: number; y: number }) => void): void;
    off(event: "objectHovered", callback: (object: AladinSource | null, xy: { x: number; y: number }) => void): void;
    off(event: "positionChanged", callback: (position: { ra: number; dec: number }) => void): void;
    off(event: "zoomChanged", callback: () => void): void;
    off(event: string, callback: (...args: unknown[]) => void): void;
  }

  export interface AladinStatic {
    init: Promise<void>;
    aladin(divOrSelector: string | HTMLElement, options?: AladinOptions): AladinInstance;
    catalog(options?: AladinCatalogOptions): AladinCatalog;
    source(ra: number, dec: number, data?: Record<string, unknown>): AladinSource;
  }

  const A: AladinStatic;
  export default A;
}
