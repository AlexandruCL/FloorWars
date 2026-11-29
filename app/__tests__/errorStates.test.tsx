import { render, screen } from '@testing-library/react-native';
import { Platform } from 'react-native';
import { api, ApiError } from '../src/api/client';
import { clearReadCache, MESSAGES } from '../src/data/useRead';
import { FloorSensors } from '../src/native/floorSensors';
import { BuildingScreen } from '../src/screens/BuildingScreen';
import { HomeScreen } from '../src/screens/HomeScreen';
import * as worker from '../src/sync/syncWorker';

jest.mock('../src/api/client', () => ({
  ...jest.requireActual('../src/api/client'),
  api: jest.fn(),
}));
jest.mock('../src/realtime/useGameEvents', () => ({
  useGameEvents: jest.fn(),
}));
const apiMock = api as unknown as jest.Mock;
const native = FloorSensors as unknown as Record<string, jest.Mock>;
const navigation = {
  navigate: jest.fn(),
  addListener: jest.fn(() => () => {}),
};
const status = (over = {}) => ({
  logging: false,
  label: '',
  has_barometer: true,
  buffered: 0,
  detecting: true,
  last_segment_ms: null,
  rejected_count: 0,
  no_checkin_count: 0,
  longest_gap_s: 0,
  gaps_over_threshold: 0,
  ...over,
});

const NETWORK = new TypeError('Network request failed');
const SERVER = new ApiError(503, {});

// Every read fails the same way; the screens must name the case.
function failAll(e: unknown) {
  apiMock.mockImplementation(async () => {
    throw e;
  });
}

beforeEach(() => {
  jest.clearAllMocks();
  clearReadCache();
  worker.resetSyncForTests();
  Platform.OS = 'android';
  native.getStatus.mockResolvedValue(status());
  native.getActiveCheckin.mockResolvedValue({
    checkin_id: 'c',
    building_id: 1,
    building_name: 'Library',
    valid_until_ms: Date.now() + 60 * 60000,
  });
  native.getPendingCount.mockResolvedValue(0);
  native.isIgnoringBatteryOptimizations.mockResolvedValue(true);
});

describe.each([
  ['no network', NETWORK, MESSAGES.offline],
  ['a 5xx', SERVER, MESSAGES.error],
])('Climb and Building with %s', (_name, error, text) => {
  test('Climb says what failed, checked in', async () => {
    failAll(error);
    await render(<HomeScreen {...({ navigation } as any)} />);
    expect(await screen.findAllByText(text)).not.toHaveLength(0);
  });

  test('Climb says what failed, not checked in', async () => {
    native.getActiveCheckin.mockResolvedValue(null);
    failAll(error);
    await render(<HomeScreen {...({ navigation } as any)} />);
    expect(await screen.findAllByText(text)).not.toHaveLength(0);
  });

  test('Building says what failed', async () => {
    failAll(error);
    await render(
      <BuildingScreen
        {...({ route: { params: { buildingId: 1 } }, navigation } as any)}
      />,
    );
    expect(await screen.findByText(text)).toBeTruthy();
  });
});

test('Climb without a barometer offers the sticker scan', async () => {
  native.getStatus.mockResolvedValue(status({ has_barometer: false }));
  native.getActiveCheckin.mockResolvedValue(null);
  failAll(NETWORK);
  await render(<HomeScreen {...({ navigation } as any)} />);
  expect(
    await screen.findByText(
      "This phone can't measure height. Scan the sticker on a stair landing after you climb.",
    ),
  ).toBeTruthy();
  expect(screen.getByText('Scan stair sticker')).toBeTruthy();
});

test('Climb says when the sensor service cannot be read', async () => {
  native.getStatus.mockRejectedValue(new Error('x'));
  native.getActiveCheckin.mockRejectedValue(new Error('x'));
  native.getPendingCount.mockRejectedValue(new Error('x'));
  native.isIgnoringBatteryOptimizations.mockRejectedValue(new Error('x'));
  failAll(NETWORK);
  await render(<HomeScreen {...({ navigation } as any)} />);
  expect(
    await screen.findByText(
      "Couldn't read the sensor service. Close and reopen the app.",
    ),
  ).toBeTruthy();
  expect(screen.getByText('Try again')).toBeTruthy();
});
