import { Alert } from 'react-native';
import { fireEvent, render, screen } from '@testing-library/react-native';
import App from '../App';
import * as Keychain from 'react-native-keychain';
import {
  endSession,
  markOnboardingSeen,
  saveTokens,
} from '../src/auth/session';
import { FloorSensors } from '../src/native/floorSensors';

const sensors = FloorSensors as jest.Mocked<typeof FloorSensors>;

const realFetch = globalThis.fetch;

beforeEach(() => markOnboardingSeen());

afterEach(() => {
  jest.restoreAllMocks();
  sensors.getPendingCount.mockResolvedValue(0);
  globalThis.fetch = realFetch;
});

async function openConfirm(pending: number) {
  sensors.getPendingCount.mockResolvedValue(pending);
  const alert = jest.spyOn(Alert, 'alert').mockImplementation(() => {});
  // Signed in with a chosen team; offline, so nothing reaches the real server.
  await Keychain.setGenericPassword('tokens', '{"access":"a","refresh":"r"}', {
    service: 'floorwars.auth',
  });
  await Keychain.setGenericPassword('team', '1', { service: 'floorwars.team' });
  globalThis.fetch = jest.fn(async () => {
    throw new TypeError('Network request failed');
  });
  await render(<App />);
  // Sign out lives on the You tab.
  await fireEvent.press(await screen.findByText('You'));
  await fireEvent.press(await screen.findByText('Sign out'));
  return alert;
}

test('confirm shows the pending count and the deletion warning', async () => {
  const alert = await openConfirm(3);
  await jest.requireActual('react').act(async () => {});
  expect(alert).toHaveBeenCalledTimes(1);
  expect(alert.mock.calls[0][1]).toBe(
    '3 climbs are not uploaded yet and will be deleted.',
  );
});

test('cancel does nothing', async () => {
  const alert = await openConfirm(1);
  const buttons = alert.mock.calls[0][2]!;
  buttons.find(b => b.text === 'Cancel')!.onPress?.();
  expect(sensors.clearPending).not.toHaveBeenCalled();
  expect(screen.queryByText('Send code')).toBeNull();
});

test('confirm ends the session and returns to the e-mail screen', async () => {
  const alert = await openConfirm(0);
  const buttons = alert.mock.calls[0][2]!;
  buttons.find(b => b.text === 'Sign out')!.onPress?.();
  expect(await screen.findByText('Send code')).toBeTruthy();
  expect(sensors.clearPending).toHaveBeenCalled();
});

test('endSession clears pending and the active check-in', async () => {
  await endSession();
  expect(sensors.clearPending).toHaveBeenCalled();
  expect(sensors.clearActiveCheckin).toHaveBeenCalled();
  // Detection stops (and drops its open climb) before the rows are cleared.
  expect(sensors.clearActiveCheckin.mock.invocationCallOrder[0]).toBeLessThan(
    sensors.clearPending.mock.invocationCallOrder[0],
  );
});

test('endSession still finishes when a native clear fails', async () => {
  const ended = jest.fn();
  const { setOnSessionEnded } = require('../src/auth/session');
  setOnSessionEnded(ended);
  sensors.clearPending.mockRejectedValueOnce(new Error('db'));
  sensors.clearActiveCheckin.mockImplementationOnce(() => {
    throw new Error('svc');
  });
  await endSession();
  expect(sensors.clearActiveCheckin).toHaveBeenCalled();
  expect(ended).toHaveBeenCalled();
  setOnSessionEnded(undefined);
});

async function signOutWithTokens(fetchImpl: jest.Mock) {
  const alert = await openConfirm(0);
  await saveTokens({ access_token: 'a', refresh_token: 'r1' } as never);
  globalThis.fetch = fetchImpl as never;
  alert.mock.calls[0][2]!.find(b => b.text === 'Sign out')!.onPress?.();
  expect(await screen.findByText('Send code')).toBeTruthy();
}

test('sign out revokes the refresh token before clearing the session', async () => {
  const fetchMock = jest.fn(async () => ({
    ok: true,
    status: 204,
    text: async () => '',
  }));
  await signOutWithTokens(fetchMock);
  const [url, init] = fetchMock.mock.calls[0] as unknown as [
    string,
    RequestInit,
  ];
  expect(url).toMatch(/\/auth\/logout$/);
  expect(JSON.parse(init.body as string)).toEqual({ refresh_token: 'r1' });
  expect(fetchMock.mock.invocationCallOrder[0]).toBeLessThan(
    (Keychain.resetGenericPassword as jest.Mock).mock.invocationCallOrder.at(
      -1,
    )!,
  );
});

test('sign out still ends the session when the logout call fails', async () => {
  await signOutWithTokens(jest.fn().mockRejectedValue(new Error('offline')));
  expect(await Keychain.getGenericPassword({ service: 'floorwars.auth' })).toBe(
    false,
  );
});
