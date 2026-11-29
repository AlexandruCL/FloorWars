import { ApiError } from '../api/client';
import type { components } from '../api/schema';
import { clock } from '../data/useRead';
import { DeviceError } from './deps';

export type Method = 'qr' | 'pick';
export type Checkin = components['schemas']['Checkin'];
export type ErrorKind =
  | 'expired'
  | 'rejected'
  | 'denied'
  | 'unavailable'
  | 'locked'
  | 'gone'
  | 'failed';

export type Phase =
  | { name: 'idle' }
  | { name: 'scanning' }
  | { name: 'submitting' }
  | { name: 'error'; kind: ErrorKind; method: Method; unlockMs: number | null };

// Problem.type values the server sends on 403/503 (server/README.md, "Check-in").
const BY_PROBLEM_TYPE: Record<string, ErrorKind> = {
  'urn:floorwars:problem:qr-expired': 'expired',
  'urn:floorwars:problem:qr-not-yet-valid': 'expired',
  'urn:floorwars:problem:qr-malformed': 'rejected',
  'urn:floorwars:problem:qr-invalid': 'rejected',
  'urn:floorwars:problem:building-unknown': 'rejected',
  'urn:floorwars:problem:qr-unavailable': 'unavailable',
  'urn:floorwars:problem:building-locked': 'locked',
};

// Reads status and Problem.type, never Problem.detail or title (the unlock time aside, unlockAt).
export function errorKind(e: unknown, method: Method): ErrorKind {
  if (e instanceof DeviceError) {
    return e.kind;
  }
  if (!(e instanceof ApiError)) {
    return 'failed';
  }
  const type = (e.problem as { type?: unknown } | undefined)?.type;
  if (typeof type === 'string' && type in BY_PROBLEM_TYPE) {
    const kind = BY_PROBLEM_TYPE[type];
    // A picked building that is gone: no code was scanned, so "not accepted" would mislead.
    return method === 'pick' && kind === 'rejected' ? 'gone' : kind;
  }
  // A 403 without a known type: the contract only says the token was refused.
  if (e.status === 403 && method === 'qr') {
    return 'rejected';
  }
  return 'failed';
}

// The unlock time of a 403 building-locked: its detail ends with it (ISO 8601, contract).
export function unlockAt(e: unknown): number | null {
  const detail =
    e instanceof ApiError
      ? (e.problem as { detail?: unknown } | undefined)?.detail
      : null;
  const iso =
    typeof detail === 'string'
      ? /\d{4}-\d\d-\d\dT[\d:.]+(Z|[+-]\d\d:\d\d)$/.exec(detail.trim())
      : null;
  const ms = iso ? Date.parse(iso[0]) : NaN;
  return Number.isFinite(ms) ? ms : null;
}

// The unlock time from the answer, else the stored lock while it lasts.
export function unlockFor(
  e: unknown,
  storedMs: number | undefined,
): number | null {
  const stored =
    storedMs !== undefined && storedMs > Date.now() ? storedMs : null;
  return unlockAt(e) ?? stored;
}

// The switch lock lasts 24 hours from the last switch (contract, POST /checkins).
export const SWITCH_LOCK_MS = 24 * 3600 * 1000;

// "14:20 today", "14:20 tomorrow", "14:20 yesterday" (DESIGN.md section 10).
export function atTime(ms: number, nowMs = Date.now()): string {
  const day = (t: number) => new Date(t).setHours(0, 0, 0, 0);
  const days = Math.round((day(ms) - day(nowMs)) / (24 * 3600 * 1000));
  const word =
    days === 0
      ? 'today'
      : days === 1
      ? 'tomorrow'
      : days === -1
      ? 'yesterday'
      : new Date(ms).toLocaleDateString('en-GB', {
          day: 'numeric',
          month: 'long',
        });
  return `${clock(ms)} ${word}`;
}

export function lockedText(unlockMs: number, nowMs = Date.now()): string {
  return `You switched building at ${atTime(
    unlockMs - SWITCH_LOCK_MS,
    nowMs,
  )}. You can switch again at ${atTime(unlockMs, nowMs)}.`;
}

// What a failed check-in says; 'locked' without a known unlock time reads as a plain failure.
export function failureText(kind: ErrorKind, unlockMs: number | null): string {
  return kind === 'locked' && unlockMs !== null
    ? lockedText(unlockMs)
    : errorMessage(kind);
}

// Every message ends with the next step.
export function errorMessage(kind: ErrorKind): string {
  switch (kind) {
    case 'expired':
      return 'This code has expired. Scan the code at the entrance again.';
    case 'rejected':
      return 'This code was not accepted. Scan the code at the building entrance.';
    case 'denied':
      return 'Camera access is off. Allow it in settings.';
    case 'unavailable':
      return 'Scanning is not available right now. Pick a building instead.';
    case 'gone':
      return 'This building is no longer in the game. Pick another one.';
    default:
      return 'Could not check in. Check your connection, wait a moment, and try again.';
  }
}
