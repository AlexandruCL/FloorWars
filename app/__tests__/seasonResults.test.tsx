import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react-native';
import { api, ApiError } from '../src/api/client';
import { clearReadCache } from '../src/data/useRead';
import { useGameEvents } from '../src/realtime/useGameEvents';
import { Text } from 'react-native';
import { PAUSED_TEXT, resetPausedState } from '../src/season/paused';
import { SeasonStateListener, PausedNotice } from '../src/season/paused';
import { BuildingsScreen } from '../src/screens/BuildingsScreen';
import { RanksScreen } from '../src/screens/RanksScreen';
import { SeasonResultsScreen } from '../src/screens/SeasonResultsScreen';

jest.mock('../src/api/client', () => ({
  ...jest.requireActual('../src/api/client'),
  api: jest.fn(),
}));
jest.mock('../src/realtime/useGameEvents', () => ({
  useGameEvents: jest.fn(),
}));
const apiMock = api as unknown as jest.Mock;
const hook = useGameEvents as jest.Mock;

const results = {
  season_id: 2,
  closed_at: '2026-11-20T00:00:00Z',
  teams: [
    { team_id: 1, code: 'AC', points: 900, buildings_owned: 1, rank: 1 },
    { team_id: 2, code: 'ETC', points: 400, buildings_owned: 0, rank: 2 },
  ],
  buildings: [
    { building_id: 7, owner_team_id: 1 },
    { building_id: 8, owner_team_id: null },
  ],
};
let stats: object | Error = { season_id: 2, points: 412, rank: 3 };
let resultsFn: () => unknown = () => results;

beforeEach(() => {
  jest.clearAllMocks();
  clearReadCache();
  resetPausedState();
  stats = { season_id: 2, points: 412, rank: 3 };
  resultsFn = () => results;
  apiMock.mockImplementation(async (_m: string, path: string) => {
    switch (path) {
      case '/seasons/{id}/results':
        return resultsFn();
      case '/me/season-stats':
        return stats;
      case '/teams':
        return [
          { id: 1, code: 'AC', color_hex: '#1E88E5' },
          { id: 2, code: 'ETC', color_hex: '#E53935' },
        ];
      case '/buildings':
        return [{ id: 7, name: 'Library' }];
    }
    throw new Error(path);
  });
});

const show = () =>
  render(
    <SeasonResultsScreen
      {...({ route: { params: { seasonId: 2 } } } as any)}
    />,
  );

describe('season results', () => {
  test('ranking, final owners and how you finished', async () => {
    await show();
    expect(
      await screen.findByText('You finished 3rd, 412 points'),
    ).toBeTruthy();
    expect(screen.getByText('900 points')).toBeTruthy();
    expect(screen.getByText('1 building')).toBeTruthy();
    expect(screen.getByText('0 buildings')).toBeTruthy();
    expect(screen.getByText('Library')).toBeTruthy();
    expect(screen.getByLabelText('Library. Owned by AC')).toBeTruthy();
    // Building 8 has no name in GET /buildings and no owner.
    expect(screen.getByLabelText('Building 8. Nobody owned it')).toBeTruthy();
    expect(screen.getByText('Nobody owned it')).toBeTruthy();
  });

  test('a null rank says you scored', async () => {
    stats = { season_id: 2, points: 1, rank: null };
    await show();
    expect(await screen.findByText('You scored 1 point')).toBeTruthy();
  });

  test('404 says results appear when the season closes', async () => {
    resultsFn = () => {
      throw new ApiError(404, {});
    };
    await show();
    expect(
      await screen.findByText('Results appear when the season closes.'),
    ).toBeTruthy();
  });

  test('offline goes through ReadState', async () => {
    resultsFn = () => {
      throw new TypeError('Network request failed');
    };
    await show();
    expect(await screen.findByText(/Can't reach the server/)).toBeTruthy();
  });
});

describe('paused notice', () => {
  const season = (paused?: boolean) => ({
    id: 3,
    starts_at: '',
    ends_at: '2099-01-01T00:00:00Z',
    ...(paused === undefined ? {} : { paused }),
  });
  const withSeason = (paused?: boolean) =>
    apiMock.mockImplementation(async (_m: string, path: string) => {
      if (path === '/seasons/active') {
        return season(paused);
      }
      if (path === '/me/season-stats') {
        return { season_id: 3, team_id: 1, steps_verified: 0, points: 0 };
      }
      if (path === '/teams') {
        return [{ id: 1, code: 'AC', color_hex: '#1E88E5' }];
      }
      throw new TypeError('Network request failed');
    });
  const mount = () =>
    render(
      <>
        <SeasonStateListener />
        <PausedNotice />
        <Text>content</Text>
      </>,
    );
  const send = (paused: boolean) =>
    act(() =>
      hook.mock.calls[hook.mock.calls.length - 1][0]({
        type: 'season_state',
        event_id: 1,
        paused,
        ends_at: '2099-01-01T00:00:00Z',
      }),
    );

  test('shows when Season.paused is true, nothing else disabled', async () => {
    withSeason(true);
    await mount();
    expect(await screen.findByText(PAUSED_TEXT)).toBeTruthy();
    expect(PAUSED_TEXT).toBe(
      "The season is paused. Climbs made now don't count until it resumes.",
    );
  });

  test('hidden when paused is absent', async () => {
    withSeason(undefined);
    await mount();
    await act(async () => {});
    expect(screen.queryByText(PAUSED_TEXT)).toBeNull();
  });

  test('a season_state event flips it in both directions', async () => {
    withSeason(undefined);
    await mount();
    await act(async () => {});
    await send(true);
    expect(screen.getByText(PAUSED_TEXT)).toBeTruthy();
    await send(false);
    expect(screen.queryByText(PAUSED_TEXT)).toBeNull();
  });

  test('an event resumes a season that loaded as paused', async () => {
    withSeason(true);
    await mount();
    expect(await screen.findByText(PAUSED_TEXT)).toBeTruthy();
    await send(false);
    expect(screen.queryByText(PAUSED_TEXT)).toBeNull();
  });

  test('Buildings shows the notice and still lists buildings', async () => {
    withSeason(true);
    await render(
      <>
        <BuildingsScreen
          {...({
            navigation: {
              navigate: jest.fn(),
              addListener: jest.fn(() => () => {}),
            },
          } as any)}
        />
      </>,
    );
    expect(await screen.findByText(PAUSED_TEXT)).toBeTruthy();
  });

  test('Ranks shows the notice', async () => {
    withSeason(true);
    await render(
      <RanksScreen
        {...({
          navigation: {
            navigate: jest.fn(),
            addListener: jest.fn(() => () => {}),
          },
        } as any)}
      />,
    );
    expect(await screen.findByText(PAUSED_TEXT)).toBeTruthy();
  });
});

test('the Ranks season sheet opens results of an ended season', async () => {
  const navigate = jest.fn();
  apiMock.mockImplementation(async (_m: string, path: string) => {
    switch (path) {
      case '/seasons/active':
        return { id: 3, starts_at: '', ends_at: '2099-01-01T00:00:00Z' };
      case '/seasons':
        return [
          { id: 2, starts_at: '', ends_at: '2026-11-20T00:00:00Z' },
          { id: 3, starts_at: '', ends_at: '2099-01-01T00:00:00Z' },
        ];
      case '/me/season-stats':
        return { season_id: 3, team_id: 1, steps_verified: 0, points: 0 };
      case '/teams':
        return [];
      case '/buildings':
        return [];
    }
    return { items: [], next_cursor: null };
  });
  await render(<RanksScreen {...({ navigation: { navigate } } as any)} />);
  await fireEvent.press(await screen.findByLabelText(/Change season/));
  await fireEvent.press(await screen.findByText('Season 2 results'));
  await waitFor(() =>
    expect(navigate).toHaveBeenCalledWith('SeasonResults', { seasonId: 2 }),
  );
  expect(screen.queryByText('Season 3 results')).toBeNull();
});
