import { render, screen } from '@testing-library/react-native';
import * as Keychain from 'react-native-keychain';
import App from '../App';
import { markOnboardingSeen } from '../src/auth/session';
import { clearReadCache } from '../src/data/useRead';

const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

// A user whose refresh token has expired: every call but the start-up season check is a 401,
// and so is the refresh. The check passes, so the app opens Main and the session ends there.
async function startWithDeadTokens(seasonCheck = true) {
  clearReadCache();
  await markOnboardingSeen();
  await Keychain.setGenericPassword('tokens', '{"access":"a","refresh":"r"}', {
    service: 'floorwars.auth',
  });
  await Keychain.setGenericPassword('team', '1', { service: 'floorwars.team' });
  globalThis.fetch = jest.fn(async (url: string) =>
    seasonCheck && url.endsWith('/seasons/active')
      ? { ok: true, status: 200, text: async () => '{"id":1}' }
      : { ok: false, status: 401, text: async () => '{}' },
  ) as never;
  await render(<App />);
}

test('an expired token ends the session and the sign-in screen says so', async () => {
  await startWithDeadTokens();
  expect(await screen.findByText('Send code')).toBeTruthy();
  expect(screen.getByText('Your session ended. Sign in again.')).toBeTruthy();
  expect(await Keychain.getGenericPassword({ service: 'floorwars.auth' })).toBe(
    false,
  );
});

test('tokens that die before the season check land on sign-in, not in Main', async () => {
  await startWithDeadTokens(false);
  expect(await screen.findByText('Send code')).toBeTruthy();
  expect(screen.getByText('Your session ended. Sign in again.')).toBeTruthy();
});

test('a fresh sign-in screen has no session line', async () => {
  await Keychain.resetGenericPassword({ service: 'floorwars.auth' });
  await render(<App />);
  expect(await screen.findByText('Send code')).toBeTruthy();
  expect(screen.queryByText('Your session ended. Sign in again.')).toBeNull();
});
