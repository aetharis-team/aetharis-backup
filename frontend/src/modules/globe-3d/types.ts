// -- UI types (frontend-only) ------------------------------------------------

export type TabId = "globe" | "tracked" | "views";

export interface GroundTrackSettings {
  showGroundTrack: boolean;
  show3DTrack: boolean;
  durationMinutes: number;
  stepSeconds: number;
}
