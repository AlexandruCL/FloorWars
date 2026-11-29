import Share from 'react-native-share';
import { api } from '../api/client';
import { endSession } from '../auth/session';
import { clearReadCache } from '../data/useRead';

// Hermes has btoa; the app's TS lib set does not declare it.
declare const btoa: (data: string) => string;

const two = (n: number) => String(n).padStart(2, '0');

// floorwars-export-{YYYY-MM-DD}, the phone's local date. The share library adds ".json".
export function exportFileName(now = new Date()): string {
  return `floorwars-export-${now.getFullYear()}-${two(
    now.getMonth() + 1,
  )}-${two(now.getDate())}`;
}

// The body goes out as the server sent it, not parsed into a type (Cristea, 2026-11-29).
// shortcut: the client parses the JSON once, so the file is that value stringified, not the raw
// bytes. react-native-share writes the data URL to the app cache; there is no file library to
// delete it afterwards (see the report, Blocked).
export async function exportMyData(now = new Date()): Promise<void> {
  const body = await api('get', '/me/export');
  // btoa takes Latin-1, so the UTF-8 bytes go in as characters first.
  const base64 = btoa(unescape(encodeURIComponent(JSON.stringify(body))));
  await Share.open({
    url: `data:application/json;base64,${base64}`,
    type: 'application/json',
    filename: exportFileName(now),
    useInternalStorage: true,
    failOnCancel: false,
  });
}

// Local data goes only after the server answered 204; any failure throws and clears nothing.
// endSession clears the outbox (clearPending) and the realtime state, then returns to sign-in.
export async function deleteMyAccount(): Promise<void> {
  await api('delete', '/me');
  clearReadCache();
  await endSession();
}
