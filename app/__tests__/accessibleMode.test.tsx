import { fireEvent, render, screen } from '@testing-library/react-native';
import { Platform } from 'react-native';
import { api } from '../src/api/client';
import {
  endSession,
  getAccessibleMode,
  setAccessibleMode,
} from '../src/auth/session';
import { clearReadCache } from '../src/data/useRead';
import { ACCESSIBLE_SUBTITLE } from '../src/landing/landingScan';
import { FloorSensors } from '../src/native/floorSensors';
import { HomeScreen } from '../src/screens/HomeScreen';
import { YouScreen } from '../src/screens/YouScreen';
import * as worker from '../src/sync/syncWorker';

jest.mock('../src/api/client', () => ({
  ...jest.requireActual('../src/api/client'),
  api: jest.fn(),
}));
const apiMock = api as unknown as jest.Mock;
const native = FloorSensors as unknown as Record<string, jest.Mock>;
const navigation = {
  navigate: jest.fn(),
  addListener: jest.fn(() => () => {}),
};

beforeEach(async () => {
  jest.clearAllMocks();
  clearReadCache();
  worker.resetSyncForTests();
  Platform.OS = 'android';
  await setAccessibleMode(false);
  apiMock.mockRejectedValue(new TypeError('Network request failed'));
  native.getStatus.mockResolvedValue({
    logging: false,
    label: '',
    has_barometer: true, // the phone can measure: only the setting offers the scan
    buffered: 0,
    detecting: true,
    last_segment_ms: null,
    rejected_count: 0,
    no_checkin_count: 0,
    longest_gap_s: 0,
    gaps_over_threshold: 0,
  });
  native.getActiveCheckin.mockResolvedValue(null);
  native.getPendingCount.mockResolvedValue(0);
  native.isIgnoringBatteryOptimizations.mockResolvedValue(true);
});

test('the setting is stored and sign-out clears it', async () => {
  expect(await getAccessibleMode()).toBe(false);
  await setAccessibleMode(true);
  expect(await getAccessibleMode()).toBe(true);
  await endSession();
  expect(await getAccessibleMode()).toBe(false);
});

test('the You row shows the approved text and saves the switch', async () => {
  await render(<YouScreen {...({ navigation } as any)} />);
  expect(await screen.findByText("I can't use stairs")).toBeTruthy();
  expect(screen.getByText(ACCESSIBLE_SUBTITLE)).toBeTruthy();
  const row = screen.getByRole('switch');
  expect(row.props.accessibilityState.checked).toBe(false);
  await fireEvent.press(row);
  expect(screen.getByRole('switch').props.accessibilityState.checked).toBe(
    true,
  );
  expect(await getAccessibleMode()).toBe(true);
});

test('with the setting on and a barometer, Climb offers the sticker scan', async () => {
  await setAccessibleMode(true);
  await render(<HomeScreen {...({ navigation } as any)} />);
  await fireEvent.press(await screen.findByText('Scan stair sticker'));
  expect(navigation.navigate).toHaveBeenCalledWith('LandingScan');
});

test('with the setting off and a barometer, Climb does not', async () => {
  await render(<HomeScreen {...({ navigation } as any)} />);
  expect(await screen.findByText('Pick a building')).toBeTruthy();
  expect(screen.queryByText('Scan stair sticker')).toBeNull();
});
