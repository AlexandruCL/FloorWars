import type { CodegenTypes, TurboModule } from 'react-native';
import { TurboModuleRegistry } from 'react-native';

export type LoggingStatus = {
  logging: boolean;
  label: string;
};

// has_barometer is snake_case to match the trace file format (T4).
export type FloorSensorsStatus = {
  logging: boolean;
  label: string;
  has_barometer: boolean;
  buffered: number;
  // Live detection (W3-1, W3-3, W3-7); the seam returns false, null and 0.
  detecting: boolean;
  last_segment_ms: number | null;
  rejected_count: number;
  no_checkin_count: number;
  longest_gap_s: number;
  gaps_over_threshold: number;
};

// Exactly the fields of the contract's Segment, which allows no others.
export type PendingSegment = {
  id: string;
  checkin_id: string;
  started_at: string; // ISO 8601 UTC
  building_id: number;
  ascent_m: number;
  duration_s: number;
  vert_speed_mps: number;
  steps: number;
  stair_prob: number;
  classifier_version: string;
};
export type ActiveCheckin = {
  checkin_id: string;
  building_id: number;
  building_name: string | null;
  valid_until_ms: number;
  switch_locked_until_ms: number; // w5-checkin: no switch to another building before it
};
export type PendingChanged = { pending: number };
// TurboModule codegen has no unions, so game events cross as JSON text.
export type GameEventJson = { json: string }; // one WsEvent from contracts/openapi.yaml
export type RealtimeState = { state: string }; // 'connecting' | 'open' | 'closed' | 'auth_needed'

export interface Spec extends TurboModule {
  startLogging(label: string): void;
  stopLogging(): void;
  getStatus(): Promise<FloorSensorsStatus>;
  // Writes the last stopped session to files/traces as CSV; resolves to the file path.
  saveTrace(placement: string): Promise<string>;
  readonly onStatusChange: CodegenTypes.EventEmitter<LoggingStatus>;
  setActiveCheckin(
    checkinId: string,
    buildingId: number,
    buildingName: string | null,
    validUntilMs: number,
    switchLockedUntilMs: number, // w5-checkin
  ): void; // w3-engine
  clearActiveCheckin(): void; // w3-engine
  getActiveCheckin(): Promise<ActiveCheckin | null>; // w3-engine
  readonly onPendingChanged: CodegenTypes.EventEmitter<PendingChanged>; // w3-engine
  getPending(limit: number): Promise<PendingSegment[]>; // oldest first, status = pending; w3-outbox
  markSynced(ids: string[]): Promise<void>; // w3-outbox
  markRejected(ids: string[], reason: string): Promise<void>; // w3-outbox
  getPendingCount(): Promise<number>; // w3-outbox
  clearPending(): Promise<void>; // w3-outbox
  // Deletes a file inside the app's cache directory (a relative path starts there); anything
  // outside is rejected with E_OUTSIDE_CACHE. Used to remove the data export after sharing.
  deleteCacheFile(path: string): Promise<void>;
  isIgnoringBatteryOptimizations(): Promise<boolean>; // w3-sync
  openBatteryOptimizationSettings(): void; // w3-sync
  // JS calls after sign-in, every token refresh, app foreground and every headless sync run.
  configureRealtime(wsUrl: string, accessToken: string | null): void; // w4-realtime
  // Team code of the joined season; buildingNamesJson is [{id,name}] from GET /buildings.
  setRealtimeContext(
    myTeamCode: string | null,
    buildingNamesJson: string,
  ): void; // w4-realtime
  startRealtime(): void; // the app is in the foreground: hold the socket; w4-realtime
  stopRealtime(): void; // the app left the foreground: release the hold; w4-realtime
  // A GameEventPage from GET /me/events, run through the same pipeline as socket events.
  deliverPolledEvents(pageJson: string): void; // w4-realtime
  getLastEventId(): Promise<number>; // w4-realtime
  clearRealtime(): void; // sign-out: forget socket, token, team, names, last id; w4-realtime
  readonly onGameEvent: CodegenTypes.EventEmitter<GameEventJson>; // w4-realtime
  readonly onRealtimeState: CodegenTypes.EventEmitter<RealtimeState>; // w4-realtime
  // The ClassifierConfig body of GET /config as JSON; stored and applied natively. w5-tuning
  setClassifierThresholds(json: string): void;
  // Wall view: keep the screen on and turn to landscape (true), or undo both (false). w6-wall
  setWallMode(on: boolean): void;
}

export default TurboModuleRegistry.getEnforcing<Spec>('FloorSensors');
