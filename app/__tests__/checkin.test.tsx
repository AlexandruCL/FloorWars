import {
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react-native';
import { Text } from 'react-native';
import { api, ApiError } from '../src/api/client';
import { clearReadCache, clock } from '../src/data/useRead';
import { DeviceError, type CheckinDeps } from '../src/checkin/deps';
import { parseQrPayload } from '../src/checkin/qr';
import {
  atTime,
  errorKind,
  errorMessage,
  lockedText,
  unlockAt,
  type ErrorKind,
} from '../src/checkin/state';
import NativeFloorSensors from '../src/native/NativeFloorSensors';
import { requestPermissions } from '../src/native/floorSensors';
import { CheckinScreen } from '../src/screens/CheckinScreen';

jest.mock('../src/api/client', () => {
  const actual = jest.requireActual('../src/api/client');
  return { ...actual, api: jest.fn() };
});
const apiMock = api as unknown as jest.Mock;
const native = jest.mocked(NativeFloorSensors);

jest.mock('../src/native/floorSensors', () => ({
  ...jest.requireActual('../src/native/floorSensors'),
  requestPermissions: jest.fn(),
}));
const permissions = jest.mocked(requestPermissions);
const ACTIVITY = 'android.permission.ACTIVITY_RECOGNITION';

// Node global in Jest; the app tsconfig has no node types.
declare const Buffer: { from(s: string): { toString(enc: string): string } };
declare const __dirname: string;
const b64url = (o: object) =>
  Buffer.from(JSON.stringify(o)).toString('base64url');
const NOW = Date.UTC(2026, 10, 2, 12, 0, 0);
const HOUR = 3600000;
const DAY = 24 * HOUR;
const token = (exp: number) =>
  `fwq1.${b64url({ b: 1, exp, kid: 'abcd1234', nbf: 0, v: 1 })}.c2ln`;
const problem = (slug: string, detail?: string) =>
  new ApiError(403, {
    type: `urn:floorwars:problem:${slug}`,
    status: 403,
    detail,
  });
// What the server sends (server/app/checkins/service.py): the unlock time ends the detail.
const lockedProblem = (unlockMs: number) =>
  problem(
    'building-locked',
    `You can switch building at ${new Date(unlockMs)
      .toISOString()
      .replace('Z', '+00:00')}`,
  );

describe('parseQrPayload', () => {
  test('valid token is returned trimmed and not expired', () => {
    const t = token(NOW / 1000 + 60);
    expect(parseQrPayload(` ${t}\n`, NOW)).toEqual({
      ok: true,
      token: t,
      expired: false,
    });
  });
  test('expired-looking token is flagged', () => {
    expect(parseQrPayload(token(NOW / 1000 - 1), NOW)).toMatchObject({
      ok: true,
      expired: true,
    });
  });
  test.each([
    ['empty', ''],
    ['a URL', 'https://example.com/menu'],
    ['wrong prefix', token(1).replace('fwq1', 'fwq2')],
    ['two parts', 'fwq1.abc'],
    ['payload not JSON', 'fwq1.bm90anNvbg.c2ln'],
    ['no exp', `fwq1.${b64url({ v: 1 })}.c2ln`],
    ['too long', `fwq1.${'a'.repeat(600)}.c2ln`],
  ])('malformed: %s', (_, raw) => {
    expect(parseQrPayload(raw, NOW)).toEqual({ ok: false });
  });
});

describe('errorKind', () => {
  test.each([
    ['qr-expired', 'expired'],
    ['qr-not-yet-valid', 'expired'],
    ['qr-malformed', 'rejected'],
    ['qr-invalid', 'rejected'],
    ['building-unknown', 'rejected'],
    ['building-locked', 'locked'],
  ])('problem %s -> %s', (slug, kind) => {
    expect(errorKind(problem(slug), 'qr')).toBe(kind);
  });
  test('pick: locked is locked, an unknown building is gone', () => {
    expect(errorKind(problem('building-locked'), 'pick')).toBe('locked');
    expect(errorKind(problem('building-unknown'), 'pick')).toBe('gone');
  });
  test('503 qr-unavailable -> unavailable', () => {
    const e = new ApiError(503, {
      type: 'urn:floorwars:problem:qr-unavailable',
    });
    expect(errorKind(e, 'qr')).toBe('unavailable');
  });
  test('ignores the detail text', () => {
    const e = new ApiError(403, {
      type: 'urn:floorwars:problem:qr-expired',
      detail: 'building-locked',
    });
    expect(errorKind(e, 'qr')).toBe('expired');
  });
  test('untyped 403 is a rejected code for qr, a failure for pick', () => {
    expect(errorKind(new ApiError(403, {}), 'qr')).toBe('rejected');
    expect(errorKind(new ApiError(403, undefined), 'pick')).toBe('failed');
  });
  test('device errors, network, 5xx, 429', () => {
    expect(errorKind(new DeviceError('denied'), 'qr')).toBe('denied');
    expect(errorKind(new DeviceError('unavailable'), 'qr')).toBe('unavailable');
    expect(errorKind(new TypeError('Network request failed'), 'qr')).toBe(
      'failed',
    );
    expect(errorKind(new ApiError(500, undefined), 'pick')).toBe('failed');
    expect(errorKind(new ApiError(429, {}), 'pick')).toBe('failed');
  });
});

describe('the switch lock', () => {
  test('unlockAt reads the ISO time at the end of the detail', () => {
    const unlock = Date.UTC(2026, 10, 3, 14, 20, 0, 123);
    expect(unlockAt(lockedProblem(unlock))).toBe(unlock);
    expect(
      unlockAt(problem('building-locked', 'Locked until 2026-11-03T14:20:00Z')),
    ).toBe(Date.UTC(2026, 10, 3, 14, 20));
    expect(unlockAt(problem('building-locked'))).toBeNull();
    expect(unlockAt(problem('building-locked', 'soon'))).toBeNull();
    expect(unlockAt(new TypeError('offline'))).toBeNull();
  });
  test('times read as today, tomorrow or yesterday', () => {
    const noon = new Date(2026, 10, 2, 12, 0).getTime(); // local time
    expect(atTime(noon + 2 * HOUR, noon)).toBe(
      `${clock(noon + 2 * HOUR)} today`,
    );
    expect(atTime(noon + 14 * HOUR, noon)).toBe(
      `${clock(noon + 14 * HOUR)} tomorrow`,
    );
    expect(atTime(noon - 14 * HOUR, noon)).toBe(
      `${clock(noon - 14 * HOUR)} yesterday`,
    );
  });
  test('the locked message names the switch and the unlock time', () => {
    const noon = new Date(2026, 10, 2, 12, 0).getTime();
    const unlock = noon + 2 * HOUR + 20 * 60000;
    expect(lockedText(unlock, noon)).toBe(
      `You switched building at ${clock(
        unlock - DAY,
      )} yesterday. You can switch again at ${clock(unlock)} today.`,
    );
  });
});

describe('copy', () => {
  const kinds: ErrorKind[] = [
    'expired',
    'rejected',
    'denied',
    'unavailable',
    'locked',
    'gone',
    'failed',
  ];
  test.each(kinds)('%s names a next step and never location', kind => {
    expect(errorMessage(kind)).toMatch(
      /scan|pick a building|pick another|try again|settings/i,
    );
    expect(errorMessage(kind)).not.toMatch(/location/i);
  });
  test('denied names the camera and settings', () => {
    expect(errorMessage('denied')).toBe(
      'Camera access is off. Allow it in settings.',
    );
  });
});

describe('no location anywhere', () => {
  // Jest runs in Node; the app tsconfig has no node types.
  const fs = jest.requireActual('fs');
  const path = jest.requireActual('path');
  const root = path.join(__dirname, '..');
  test('the manifest asks for no location permission', () => {
    const manifest = fs.readFileSync(
      path.join(root, 'android/app/src/main/AndroidManifest.xml'),
      'utf8',
    );
    expect(manifest).not.toMatch(/LOCATION/);
  });
  test('no source file or dependency uses location', () => {
    const pkg = JSON.parse(
      fs.readFileSync(path.join(root, 'package.json'), 'utf8'),
    );
    expect(
      Object.keys({ ...pkg.dependencies, ...pkg.devDependencies }),
    ).not.toContain('@react-native-community/geolocation');
    const files: string[] = fs
      .readdirSync(path.join(root, 'src'), { recursive: true })
      .filter((f: string) => /\.tsx?$/.test(f) && !f.endsWith('schema.ts'));
    expect(files.length).toBeGreaterThan(10);
    const hits = files.filter(f =>
      /geolocation|ACCESS_(FINE|COARSE)_LOCATION|getPosition/i.test(
        fs.readFileSync(path.join(root, 'src', f), 'utf8'),
      ),
    );
    expect(hits).toEqual([]);
  });
});

describe('CheckinScreen', () => {
  const nav: any = {
    goBack: jest.fn(),
    navigate: jest.fn(),
    addListener: jest.fn(() => () => {}),
  };
  const created = (over = {}) => ({
    id: 'u',
    building_id: 2,
    method: 'qr',
    valid_from: new Date().toISOString(),
    valid_until: new Date(Date.now() + DAY).toISOString(),
    switch_locked_until: new Date(Date.now() + DAY).toISOString(),
    ...over,
  });
  const BUILDINGS = [
    { id: 2, name: 'Building X' },
    { id: 7, name: 'Library' },
  ];
  // GET /buildings, POST /checkins answering `post`; standings fail (rows stay unlit).
  const server = (post: () => unknown) =>
    apiMock.mockImplementation(async (_m, path) => {
      switch (path) {
        case '/checkins':
          return post();
        case '/buildings':
          return BUILDINGS;
        default:
          throw new ApiError(500, undefined);
      }
    });
  const goodCode = () => token(Date.now() / 1000 + 600);
  const deps = (over: Partial<CheckinDeps> = {}): CheckinDeps => ({
    ScannerView: ({ onScan }) => (
      <Text onPress={() => onScan(goodCode())}>fake-camera</Text>
    ),
    requestCameraPermission: async () => true,
    ...over,
  });
  const open = (d: CheckinDeps = deps()) =>
    render(<CheckinScreen navigation={nav} route={{} as any} deps={d} />);
  const scan = async () => {
    await fireEvent.press(screen.getByText('Scan entrance code'));
    await fireEvent.press(await screen.findByText('fake-camera'));
  };
  const pick = async (name: string) => {
    await fireEvent.press(screen.getByText('Pick a building'));
    await fireEvent.press(await screen.findByLabelText(new RegExp(`^${name}`)));
  };
  const posts = () => apiMock.mock.calls.filter(c => c[1] === '/checkins');
  beforeEach(() => {
    apiMock.mockReset();
    clearReadCache();
    nav.navigate.mockClear();
    native.setActiveCheckin.mockClear();
    native.getActiveCheckin.mockResolvedValue(null);
    permissions.mockReset();
    permissions.mockResolvedValue({ [ACTIVITY]: 'granted' });
  });

  test('asks for nothing until a button is tapped', async () => {
    const d = deps({ requestCameraPermission: jest.fn(async () => true) });
    await open(d);
    expect(d.requestCameraPermission).not.toHaveBeenCalled();
    expect(apiMock).not.toHaveBeenCalled();
    expect(screen.queryByText('Use my location')).toBeNull();
  });

  test('scan sends the token once, stores the check-in with its lock, and goes back to Climb', async () => {
    const c = created();
    server(() => c);
    await open();
    await fireEvent.press(screen.getByText('Scan entrance code'));
    const cam = await screen.findByText('fake-camera');
    await fireEvent.press(cam);
    await fireEvent.press(cam); // a second frame with the same code is ignored
    await waitFor(() =>
      expect(nav.navigate).toHaveBeenCalledWith('Tabs', { screen: 'Climb' }),
    );
    expect(posts()).toHaveLength(1);
    expect(posts()[0][2].body).toMatchObject({ method: 'qr' });
    expect(native.setActiveCheckin).toHaveBeenCalledWith(
      'u',
      2,
      'Building X',
      Date.parse(c.valid_until),
      Date.parse(c.switch_locked_until),
    );
  });

  test('the check-in reaches native before the dialogs, and again after a grant so detection starts', async () => {
    server(() => created());
    await open();
    await scan();
    await waitFor(() => expect(permissions).toHaveBeenCalledTimes(1));
    expect(native.setActiveCheckin.mock.invocationCallOrder[0]).toBeLessThan(
      permissions.mock.invocationCallOrder[0],
    );
    await waitFor(() =>
      expect(native.setActiveCheckin).toHaveBeenCalledTimes(2),
    );
  });

  test('a permission prompt that never answers does not hold up the way back', async () => {
    permissions.mockReturnValue(new Promise(() => {}));
    server(() => created());
    await open();
    await scan();
    await waitFor(() => expect(nav.navigate).toHaveBeenCalled());
    expect(native.setActiveCheckin).toHaveBeenCalledTimes(1);
  });

  test.each([
    ['denied', () => permissions.mockResolvedValue({ [ACTIVITY]: 'denied' })],
    [
      'a failed prompt',
      () => permissions.mockRejectedValue(new Error('no activity')),
    ],
  ])('%s still stores the check-in', async (_, setUp) => {
    setUp();
    server(() => created());
    await open();
    await scan();
    await waitFor(() => expect(permissions).toHaveBeenCalled());
    expect(native.setActiveCheckin).toHaveBeenCalledTimes(1);
  });

  test('failed check-in does not touch the native service', async () => {
    server(() => {
      throw problem('qr-invalid');
    });
    await open();
    await scan();
    expect(await screen.findByText(/was not accepted/)).toBeTruthy();
    expect(native.setActiveCheckin).not.toHaveBeenCalled();
    expect(permissions).not.toHaveBeenCalled();
  });

  test('expired-looking code is not sent', async () => {
    await open(
      deps({
        ScannerView: ({ onScan }) => (
          <Text onPress={() => onScan(token(1))}>fake-camera</Text>
        ),
      }),
    );
    await scan();
    expect(await screen.findByText(/has expired/)).toBeTruthy();
    expect(apiMock).not.toHaveBeenCalled();
  });

  test('camera permission denied offers Settings and picking a building', async () => {
    await open(deps({ requestCameraPermission: async () => false }));
    await fireEvent.press(screen.getByText('Scan entrance code'));
    expect(await screen.findByText(/Camera access is off/)).toBeTruthy();
    expect(screen.getByText('Open settings')).toBeTruthy();
    expect(screen.getByText('Pick a building')).toBeTruthy();
  });

  test('a QR switch inside 24 hours shows the locked message with both times', async () => {
    const unlock = Date.now() + 3 * HOUR;
    server(() => {
      throw lockedProblem(unlock);
    });
    await open();
    await scan();
    expect(
      await screen.findByText(
        `You switched building at ${atTime(
          unlock - DAY,
        )}. You can switch again at ${atTime(unlock)}.`,
      ),
    ).toBeTruthy();
    expect(native.setActiveCheckin).not.toHaveBeenCalled();
  });

  test('rejected token, then success even when the building name cannot be fetched', async () => {
    apiMock.mockRejectedValueOnce(problem('qr-invalid'));
    await open();
    await scan();
    expect(await screen.findByText(/was not accepted/)).toBeTruthy();

    apiMock.mockReset();
    apiMock.mockImplementation(async (_m, path) => {
      if (path === '/checkins') {
        return created();
      }
      throw new TypeError('offline');
    });
    await fireEvent.press(screen.getByText('Scan again'));
    await fireEvent.press(await screen.findByText('fake-camera'));
    await waitFor(() => expect(nav.navigate).toHaveBeenCalled());
    // No name from GET /buildings: null, not the display fallback.
    expect(native.setActiveCheckin).toHaveBeenCalledWith(
      'u',
      2,
      null,
      expect.any(Number),
      expect.any(Number),
    );
  });

  describe('pick', () => {
    test('tapping a building opens the confirm sheet and submits pick', async () => {
      const c = created({ building_id: 7, method: 'pick' });
      server(() => c);
      await open();
      await pick('Library');
      expect(await screen.findByText('Check in to Library?')).toBeTruthy();
      expect(
        screen.getByText(
          `Your climbs count here for 24 hours. You can't switch to another building until ${atTime(
            Date.now() + DAY,
          )}.`,
        ),
      ).toBeTruthy();
      expect(posts()).toHaveLength(0);
      await fireEvent.press(screen.getByText('Check in here'));
      await waitFor(() =>
        expect(nav.navigate).toHaveBeenCalledWith('Tabs', { screen: 'Climb' }),
      );
      expect(posts()).toHaveLength(1);
      expect(posts()[0][2].body).toEqual({ method: 'pick', building_id: 7 });
      expect(native.setActiveCheckin).toHaveBeenCalledWith(
        'u',
        7,
        'Library',
        Date.parse(c.valid_until),
        Date.parse(c.switch_locked_until),
      );
    });

    test('Cancel closes the sheet without a request', async () => {
      server(() => created());
      await open();
      await pick('Library');
      await fireEvent.press(await screen.findByText('Cancel'));
      expect(screen.queryByText('Check in to Library?')).toBeNull();
      expect(posts()).toHaveLength(0);
    });

    test('the same building again says Renew for 24 hours and keeps the lock it has', async () => {
      const lock = Date.now() + 5 * HOUR;
      native.getActiveCheckin.mockResolvedValue({
        checkin_id: 'c',
        building_id: 7,
        building_name: 'Library',
        valid_until_ms: Date.now() + 20 * HOUR,
        switch_locked_until_ms: lock,
      });
      server(() => created({ building_id: 7 }));
      await open();
      await pick('Library');
      expect(await screen.findByText('Renew for 24 hours')).toBeTruthy();
      expect(screen.queryByText('Check in here')).toBeNull();
      expect(
        screen.getByText(
          `Your climbs count here for 24 hours. You can't switch to another building until ${atTime(
            lock,
          )}.`,
        ),
      ).toBeTruthy();
      await fireEvent.press(screen.getByText('Renew for 24 hours'));
      await waitFor(() => expect(posts()).toHaveLength(1));
      expect(posts()[0][2].body).toEqual({ method: 'pick', building_id: 7 });
    });

    test('403 building-locked shows the locked message with both times and keeps the sheet', async () => {
      const unlock = Date.now() + 2 * HOUR;
      server(() => {
        throw lockedProblem(unlock);
      });
      await open();
      await pick('Library');
      await fireEvent.press(await screen.findByText('Check in here'));
      expect(
        await screen.findByText(
          `You switched building at ${atTime(
            unlock - DAY,
          )}. You can switch again at ${atTime(unlock)}.`,
        ),
      ).toBeTruthy();
      expect(screen.getByText('Check in to Library?')).toBeTruthy();
      expect(native.setActiveCheckin).not.toHaveBeenCalled();
      expect(nav.navigate).not.toHaveBeenCalled();
    });

    test('a picked building that left the game: back on a fresh list with the message', async () => {
      server(() => {
        throw problem('building-unknown');
      });
      await open();
      await pick('Library');
      const reads = () =>
        apiMock.mock.calls.filter(c => c[1] === '/buildings').length;
      const before = reads();
      await fireEvent.press(await screen.findByText('Check in here'));
      expect(
        await screen.findByText(
          'This building is no longer in the game. Pick another one.',
        ),
      ).toBeTruthy();
      expect(screen.queryByText('Check in to Library?')).toBeNull();
      expect(await screen.findByLabelText(/^Building X/)).toBeTruthy();
      expect(reads()).toBeGreaterThan(before);
      expect(native.setActiveCheckin).not.toHaveBeenCalled();
    });

    test('offline submit says so', async () => {
      server(() => {
        throw new TypeError('Network request failed');
      });
      await open();
      await pick('Library');
      await fireEvent.press(await screen.findByText('Check in here'));
      expect(
        await screen.findByText(
          'Could not check in. Check your connection, wait a moment, and try again.',
        ),
      ).toBeTruthy();
    });

    test('the list is loading', async () => {
      apiMock.mockImplementation(() => new Promise(() => {}));
      await open();
      await fireEvent.press(screen.getByText('Pick a building'));
      expect(await screen.findByLabelText('Loading')).toBeTruthy();
    });

    test.each([
      ['empty', async () => [], 'No buildings are set up for this season yet.'],
      [
        'offline',
        async () => {
          throw new TypeError('offline');
        },
        "Can't reach the server. Check your connection, then pull down to retry.",
      ],
      [
        '5xx',
        async () => {
          throw new ApiError(503, undefined);
        },
        'Something went wrong loading this. Pull down to retry.',
      ],
    ])('the list is %s', async (_, answer, text) => {
      apiMock.mockImplementation(answer);
      await open();
      await fireEvent.press(screen.getByText('Pick a building'));
      expect(await screen.findByText(text)).toBeTruthy();
    });
  });
});
