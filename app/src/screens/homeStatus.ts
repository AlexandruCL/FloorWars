import { atTime } from '../checkin/state';
import type { ActiveCheckin } from '../native/NativeFloorSensors';
import type { SyncState } from '../sync/syncWorker';

// Hours left on a check-in: round up, never below zero. The phone clock is all we have here.
export function hoursLeftMs(c: ActiveCheckin, nowMs: number): number {
  return Math.max(0, Math.ceil((c.valid_until_ms - nowMs) / 3600000));
}

// The switch lock, while it lasts: "You can switch at 14:20 tomorrow" (DESIGN.md section 10).
export function switchLine(
  c: ActiveCheckin | null,
  nowMs: number,
): string | null {
  return c && c.switch_locked_until_ms > nowMs
    ? `You can switch at ${atTime(c.switch_locked_until_ms, nowMs)}`
    : null;
}

// Android only, and only when the app is known not to be exempt. Unknown (null) shows nothing.
export function showBatteryHint(os: string, ignoring: boolean | null): boolean {
  return os === 'android' && ignoring === false;
}

export type ProblemKind = 'stuck' | 'offline' | 'signed_out' | 'error' | null;

export function problemKind(sync: SyncState): ProblemKind {
  if (sync.stuck) {
    return 'stuck';
  }
  switch (sync.last?.outcome) {
    case 'offline':
      return 'offline';
    case 'signed_out':
      return 'signed_out';
    case 'error':
      return 'error';
    default:
      return null;
  }
}

export function problemText(kind: NonNullable<ProblemKind>, sync: SyncState) {
  switch (kind) {
    case 'stuck':
      return sync.stuck?.kind === 'device-unknown'
        ? 'This phone is not registered to your account, so uploads are paused. Your climbs are kept. Sign out and back in, or update the app.'
        : 'The server refused an upload and the app cannot fix it by retrying. Your climbs are kept. Update the app.';
    case 'offline':
      return 'No connection to the server. Climbs upload on their own when it is back.';
    case 'signed_out':
      return 'You are signed out, so nothing uploads.';
    case 'error':
      return 'The last upload did not finish. Climbs are kept and will be tried again.';
  }
}

export function lastSyncText(sync: SyncState): string {
  const last = sync.last;
  if (!last) {
    return 'Not yet since the app opened';
  }
  const at = new Date(last.at).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });
  switch (last.outcome) {
    case 'synced':
      return `${at}, ${last.synced} uploaded${
        last.rejected ? `, ${last.rejected} rejected` : ''
      }`;
    case 'idle':
      return `${at}, nothing to upload`;
    case 'waiting':
      return `${at}, server asked to wait`;
    case 'offline':
      return `${at}, no connection`;
    case 'signed_out':
      return `${at}, signed out`;
    case 'stuck':
      return `${at}, stopped`;
    default:
      return `${at}, failed`;
  }
}

export function timeText(ms: number | null): string {
  return ms === null
    ? 'No segment yet'
    : new Date(ms).toLocaleTimeString([], {
        hour: '2-digit',
        minute: '2-digit',
      });
}
