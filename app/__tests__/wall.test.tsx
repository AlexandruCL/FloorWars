import { act, render, screen, userEvent } from '@testing-library/react-native';
import { api } from '../src/api/client';
import { clearReadCache, clock } from '../src/data/useRead';
import { FloorSensors } from '../src/native/floorSensors';
import { useGameEvents } from '../src/realtime/useGameEvents';
import { WallScreen } from '../src/screens/WallScreen';

jest.mock('../src/api/client', () => ({
  ...jest.requireActual('../src/api/client'),
  api: jest.fn(),
}));
jest.mock('../src/realtime/useGameEvents', () => ({
  useGameEvents: jest.fn(),
}));
const apiMock = api as unknown as jest.Mock;
const hook = useGameEvents as jest.Mock;
const native = FloorSensors as unknown as Record<string, jest.Mock>;

let listeners: Record<string, () => void>;
const navigation = {
  goBack: jest.fn(),
  isFocused: jest.fn(() => true),
  addListener: jest.fn((event: string, cb: () => void) => {
    listeners[event] = cb;
    return () => delete listeners[event];
  }),
};

const AC = { team_id: 1, code: 'AC', color_hex: '#112233', points: 30 };
const ETC = { team_id: 2, code: 'ETC', color_hex: '#445566', points: 10 };
const CLAIMED = '2026-11-10T10:00:00Z';
const standings = (over = {}) => ({
  building_id: 7,
  season_id: 1,
  owner: { id: 1, code: 'AC', color_hex: '#112233' },
  claimed_at: CLAIMED,
  teams: [ETC, AC],
  ...over,
});
// The bar is hidden from screen readers; the totals carry the numbers.
const HIDDEN = { includeHiddenElements: true };
let standingsResult: () => Promise<unknown>;
let standingsCalls: number;
let socket: string;

beforeEach(() => {
  jest.clearAllMocks();
  clearReadCache();
  listeners = {};
  standingsCalls = 0;
  socket = 'open';
  standingsResult = async () => standings();
  hook.mockImplementation(() => ({ status: socket }));
  apiMock.mockImplementation(async (_m: string, path: string) => {
    if (path === '/buildings') {
      return [{ id: 7, name: 'Library' }];
    }
    standingsCalls++;
    return standingsResult();
  });
});

const show = () =>
  render(
    <WallScreen
      {...({ route: { params: { buildingId: 7 } }, navigation } as any)}
    />,
  );
const event = (e: object) =>
  act(() => hook.mock.calls[hook.mock.calls.length - 1][0](e));

test('the name, the bar, each total and the last flip', async () => {
  await show();
  expect(await screen.findByText('30 points')).toBeOnTheScreen();
  expect(screen.getByRole('header', { name: 'Library' })).toBeOnTheScreen();
  expect(screen.getByText('10 points')).toBeOnTheScreen();
  expect(screen.getByTestId('bar-AC', HIDDEN)).toHaveStyle({ flex: 30 });
  expect(screen.getByTestId('bar-ETC', HIDDEN)).toHaveStyle({ flex: 10 });
  expect(
    screen.getByText(`AC took it at ${clock(Date.parse(CLAIMED))}`),
  ).toBeOnTheScreen();
  expect(screen.queryByText('Live updates paused')).not.toBeOnTheScreen();
  expect(apiMock).toHaveBeenCalledWith('get', '/buildings/{id}/standings', {
    path: { id: 7 },
  });
});

test('loading shows the bar outline and no numbers', async () => {
  standingsResult = () => new Promise(() => {});
  await show();
  expect(screen.getByLabelText('Loading')).toBeOnTheScreen();
  expect(screen.queryByText(/points/)).not.toBeOnTheScreen();
  expect(screen.queryByText(/took it at/)).not.toBeOnTheScreen();
});

test('offline: the message and Retry, which reads again', async () => {
  standingsResult = async () => {
    throw new TypeError('Network request failed');
  };
  await show();
  expect(
    await screen.findByText('Standings unavailable. Check your connection.'),
  ).toBeOnTheScreen();
  standingsResult = async () => standings();
  await userEvent.press(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByText('30 points')).toBeOnTheScreen();
  expect(standingsCalls).toBe(2);
});

test('socket down: the last numbers stay with a paused line', async () => {
  socket = 'closed';
  await show();
  expect(await screen.findByText('30 points')).toBeOnTheScreen();
  expect(screen.getByText('Live updates paused')).toBeOnTheScreen();
});

test('no score yet', async () => {
  standingsResult = async () =>
    standings({ owner: null, claimed_at: null, teams: [] });
  await show();
  expect(
    await screen.findByText('No climbs here yet this season.'),
  ).toBeOnTheScreen();
  expect(screen.queryByText(/took it at/)).not.toBeOnTheScreen();
});

test('a flip updates the bar, the totals and the last-flip line', async () => {
  await show();
  await screen.findByText('30 points');
  const at = '2026-12-07T14:02:00Z';
  standingsResult = async () =>
    standings({
      owner: { id: 2, code: 'ETC', color_hex: '#445566' },
      claimed_at: at,
      teams: [AC, { ...ETC, points: 41 }],
    });
  await event({
    type: 'building_flipped',
    event_id: 9,
    building_id: 7,
    from_team: 'AC',
    to_team: 'ETC',
    at,
  });
  expect(await screen.findByText('41 points')).toBeOnTheScreen();
  expect(
    screen.getByText(`ETC took it at ${clock(Date.parse(at))}`),
  ).toBeOnTheScreen();
  expect(screen.getByTestId('bar-ETC', HIDDEN)).toHaveStyle({ flex: 41 });
  expect(standingsCalls).toBe(2);
});

test('a flip for another building changes nothing', async () => {
  await show();
  await screen.findByText('30 points');
  await event({
    type: 'building_flipped',
    event_id: 9,
    building_id: 8,
    from_team: 'AC',
    to_team: 'ETC',
    at: '2026-12-07T14:02:00Z',
  });
  expect(standingsCalls).toBe(1);
  expect(screen.queryByText(/ETC took it/)).not.toBeOnTheScreen();
});

test('wall mode on focus, off on blur and on unmount', async () => {
  await show();
  expect(native.setWallMode).toHaveBeenLastCalledWith(true);
  await act(() => listeners.blur());
  expect(native.setWallMode).toHaveBeenLastCalledWith(false);
  await act(() => listeners.focus());
  expect(native.setWallMode).toHaveBeenLastCalledWith(true);
  await screen.unmount();
  expect(native.setWallMode).toHaveBeenLastCalledWith(false);
});

test('close goes back', async () => {
  await show();
  await userEvent.press(screen.getByRole('button', { name: 'Close' }));
  expect(navigation.goBack).toHaveBeenCalled();
});
