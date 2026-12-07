import { act, render, screen, userEvent } from '@testing-library/react-native';
import { api } from '../src/api/client';
import { atTime } from '../src/checkin/state';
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

const wall = () => (
  <WallScreen
    {...({ route: { params: { buildingId: 7 } }, navigation } as any)}
  />
);
const show = () => render(wall());
const event = (e: object) =>
  act(() => hook.mock.calls[hook.mock.calls.length - 1][0](e));

test('the drawing, the name, each total and the last flip', async () => {
  await show();
  expect(await screen.findByText('30 points')).toBeOnTheScreen();
  expect(screen.getByRole('header', { name: 'Library' })).toBeOnTheScreen();
  expect(
    screen.getByLabelText(
      'Library. Owned by AC. AC 75 percent, ETC 25 percent.',
    ),
  ).toBeOnTheScreen();
  expect(screen.getByText('10 points')).toBeOnTheScreen();
  expect(
    screen.getByText(`AC took it at ${atTime(Date.parse(CLAIMED))}`),
  ).toBeOnTheScreen();
  expect(screen.queryByText('Live updates paused')).not.toBeOnTheScreen();
  expect(apiMock).toHaveBeenCalledWith('get', '/buildings/{id}/standings', {
    path: { id: 7 },
  });
});

test('worst cases: a 40-character team code and 12 teams', async () => {
  const long = 'X'.repeat(40);
  const teams = Array.from({ length: 12 }, (_, i) => ({
    team_id: i + 1,
    code: i === 0 ? long : `T${i}`,
    color_hex: '#000000',
    points: 77_550_905 - i,
  }));
  standingsResult = async () =>
    standings({
      owner: { id: 1, code: long, color_hex: '#000000' },
      teams,
    });
  await show();
  const top = await screen.findByText('77,550,905 points');
  // No layout engine here: check that the row may wrap the total under the tag.
  expect(top.parent).toHaveStyle({ flexWrap: 'wrap' });
  expect(screen.getAllByText(/^[\d,]+ points$/)).toHaveLength(12);
  expect(screen.getAllByText(long).length).toBeGreaterThan(0);
  expect(
    screen.getByText(new RegExp(`^${long} took it at `)),
  ).toBeOnTheScreen();
});

test('a claim from yesterday says so', async () => {
  const y = new Date();
  y.setDate(y.getDate() - 1);
  y.setHours(9, 5, 0, 0);
  standingsResult = async () => standings({ claimed_at: y.toISOString() });
  await show();
  expect(
    await screen.findByText(`AC took it at ${clock(y.getTime())} yesterday`),
  ).toBeOnTheScreen();
});

test('loading: the drawing unlit and no numbers', async () => {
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

test('the first connect is not a pause', async () => {
  socket = 'connecting';
  await show();
  expect(await screen.findByText('30 points')).toBeOnTheScreen();
  expect(screen.queryByText('Live updates paused')).not.toBeOnTheScreen();
});

test('socket dropped after open: the numbers stay, paused until it reopens', async () => {
  socket = 'connecting';
  await show();
  await screen.findByText('30 points');
  for (const [state, paused] of [
    ['open', false],
    ['closed', true],
    ['connecting', true],
    ['open', false],
  ] as const) {
    socket = state;
    await screen.rerender(wall());
    expect(screen.getByText('30 points')).toBeOnTheScreen();
    expect(!!screen.queryByText('Live updates paused')).toBe(paused);
  }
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

test('a flip updates the drawing, the totals and the last-flip line', async () => {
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
    screen.getByText(`ETC took it at ${atTime(Date.parse(at))}`),
  ).toBeOnTheScreen();
  expect(
    screen.getByLabelText(
      'Library. Owned by ETC. ETC 58 percent, AC 42 percent.',
    ),
  ).toBeOnTheScreen();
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
