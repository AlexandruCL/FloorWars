import Share from 'react-native-share';
import { api } from '../api/client';
import { FloorSensors } from '../native/floorSensors';
import { endSession } from '../auth/session';
import { clearReadCache } from '../data/useRead';

// Hermes has btoa; the app's TS lib set does not declare it.
declare const btoa: (data: string) => string;

// The share sheet failed, which says nothing about the network.
export class ShareFailed extends Error {
  constructor(readonly cause: unknown) {
    super('Share failed');
  }
}

const two = (n: number) => String(n).padStart(2, '0');

// floorwars-export-{YYYY-MM-DD}, the phone's local date. The share library adds ".json".
export function exportFileName(now = new Date()): string {
  return `floorwars-export-${now.getFullYear()}-${two(
    now.getMonth() + 1,
  )}-${two(now.getDate())}`;
}

// The body goes out as the server sent it, not parsed into a type (Cristea, 2026-11-29).
// shortcut: the client parses the JSON once, so the file is that value stringified, not the raw
// bytes (accepted by Cristea, 2026-11-29). The cache copy is deleted once the sheet closes.
export async function exportMyData(now = new Date()): Promise<void> {
  const body = await api('get', '/me/export');
  // btoa takes Latin-1, so the UTF-8 bytes go in as characters first.
  const base64 = btoa(unescape(encodeURIComponent(JSON.stringify(body))));
  const filename = exportFileName(now);
  try {
    await Share.open({
      url: `data:application/json;base64,${base64}`,
      type: 'application/json',
      filename,
      useInternalStorage: true,
      failOnCancel: false,
    });
  } catch (e) {
    throw new ShareFailed(e);
  } finally {
    // react-native-share wrote the file to <cacheDir>/Download/<filename>.json (internal storage).
    await FloorSensors.deleteCacheFile(`Download/${filename}.json`).catch(
      () => {},
    );
  }
}

// Local data goes only after the server answered 204; any failure throws and clears nothing.
// endSession clears the outbox (clearPending) and the realtime state, then returns to sign-in.
export async function deleteMyAccount(): Promise<void> {
  await api('delete', '/me');
  clearReadCache();
  await endSession();
}
