import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react-native';
import { Text } from 'react-native';
import Share from 'react-native-share';
import { captureRef, releaseCapture } from 'react-native-view-shot';
import { api } from '../src/api/client';
import { clearReadCache } from '../src/data/useRead';
import { FloorSensors } from '../src/native/floorSensors';
import { FlipBanner } from '../src/realtime/FlipBanner';
import { useGameEvents } from '../src/realtime/useGameEvents';
import { BuildingScreen } from '../src/screens/BuildingScreen';
import { YouScreen } from '../src/screens/YouScreen';
import { FlipCard, SeasonCard, StandingsCard } from '../src/share/cards';
import {
  CARD_FAILED,
  ShareButton,
  useShareCard,
} from '../src/share/useShareCard';

jest.mock('../src/api/client', () => ({
  ...jest.requireActual('../src/api/client'),
  api: jest.fn(),
}));
jest.mock('../src/realtime/useGameEvents', () => ({
  useGameEvents: jest.fn(),
}));
jest.mock('@react-navigation/native', () => ({
  ...jest.requireActual('@react-navigation/native'),
  useNavigation: () => ({ navigate: jest.fn() }),
}));
const apiMock = api as unknown as jest.Mock;
const capture = captureRef as jest.Mock;
const open = Share.open as jest.Mock;
const release = releaseCapture as jest.Mock;
const navigation = {
  navigate: jest.fn(),
  addListener: jest.fn(() => () => {}),
};

const AC = { code: 'AC', color_hex: '#1E88E5', points: 30 };
const ETC = { code: 'ETC', color_hex: '#E53935', points: 10 };
const LONG =
  'Faculty of Electronics, Telecommunications, and Information Technologies';

// What no card may carry (DESIGN.md section 13 and the W5-4 rules).
function expectNoIdentity() {
  const all = JSON.stringify(screen.toJSON());
  expect(all).not.toMatch(/@/);
  expect(all).not.toMatch(/user[_ ]?id|device[_ ]?id|e-?mail/i);
}

beforeEach(() => {
  jest.clearAllMocks();
  clearReadCache();
  capture.mockImplementation(() => Promise.resolve('/data/cache/card.png'));
  open.mockImplementation(() => Promise.resolve({ success: true }));
});

describe('cards', () => {
  test('standings card: drawing, name, owner, top three with points and share', async () => {
    await render(
      <StandingsCard
        buildingId={7}
        name="Library"
        owner="AC"
        teams={[
          ETC,
          AC,
          { code: 'MEC', color_hex: '#43A047', points: 5 },
          { code: 'IT', color_hex: '#F9A825', points: 1 },
        ]}
      />,
    );
    expect(screen.getByText('FloorWars')).toBeTruthy();
    expect(screen.getByText('Library')).toBeTruthy();
    expect(screen.getByText('Owned by AC')).toBeTruthy();
    expect(screen.getByText('30 points')).toBeTruthy();
    expect(screen.getByText('65%')).toBeTruthy();
    expect(screen.queryByText('1 point')).toBeNull(); // only the top three
    expectNoIdentity();
  });

  test('standings card worst cases: 72-character name, 0 points, 12 teams', async () => {
    const twelve = Array.from({ length: 12 }, (_, i) => ({
      code: `T${i}`,
      color_hex: '#000000',
      points: 12 - i,
    }));
    await render(
      <StandingsCard buildingId={3} name={LONG} owner={null} teams={twelve} />,
    );
    expect(LONG).toHaveLength(72);
    expect(screen.getByText(LONG)).toBeTruthy();
    expect(screen.getByText('Nobody owns it yet')).toBeTruthy();
    expect(screen.getAllByText(/ points?$/)).toHaveLength(3);
    await screen.unmount();
    await render(
      <StandingsCard
        buildingId={3}
        name="Library"
        owner={null}
        teams={[{ ...AC, points: 0 }]}
      />,
    );
    expect(
      screen.getByText(/No team has points here in the last 7 days/),
    ).toBeTruthy();
    await screen.unmount();
    await render(
      <StandingsCard buildingId={3} name="Library" owner={null} teams={[]} />,
    );
    expect(
      screen.getByText(/No team has points here in the last 7 days/),
    ).toBeTruthy();
  });

  test('season card: tag, floors estimate, points, rank, season line', async () => {
    await render(
      <SeasonCard
        team={{ code: 'AC', color_hex: '#1E88E5' }}
        steps={2300}
        points={2204}
        rankText="14th"
        seasonLine="Season 3, ends Sunday"
      />,
    );
    expect(screen.getByText('AC')).toBeTruthy();
    expect(screen.getByText('115')).toBeTruthy();
    expect(screen.getByText('floors (estimate)')).toBeTruthy();
    expect(screen.getByText('2,204')).toBeTruthy();
    expect(screen.getByText('14th')).toBeTruthy();
    expect(screen.getByText('Season 3, ends Sunday')).toBeTruthy();
    expectNoIdentity();
  });

  test('season card with no rank and 1 point', async () => {
    await render(
      <SeasonCard
        team={{ code: 'AC', color_hex: '#000000' }}
        steps={0}
        points={1}
        rankText={null}
        seasonLine="Season 3, ends Sunday"
      />,
    );
    expect(screen.getByText('point')).toBeTruthy();
    expect(screen.queryByText('in Players')).toBeNull();
  });

  test('flip card: who took which building, and when', async () => {
    await render(
      <FlipCard
        buildingId={7}
        name={LONG}
        to={{ code: 'ETC', color_hex: '#E53935' }}
        at={Date.parse('2026-11-29T14:02:00')}
      />,
    );
    expect(screen.getByText(`ETC took ${LONG}`)).toBeTruthy();
    expect(screen.getByText(/29 November, /)).toBeTruthy();
    expectNoIdentity();
  });
});

function Harness({ ready = true }: { ready?: boolean }) {
  const card = useShareCard(ready ? <Text>the card</Text> : null);
  return (
    <>
      <ShareButton card={card} title="Share it" />
      {card.notice}
      {card.host}
    </>
  );
}

describe('share flow', () => {
  test('hidden until the data has loaded', async () => {
    await render(<Harness ready={false} />);
    expect(screen.queryByText('Share it')).toBeNull();
  });

  test('captures a 1080 x 1920 PNG, opens the sheet with it, then deletes the file', async () => {
    await render(<Harness />);
    await fireEvent.press(screen.getByText('Share it'));
    await waitFor(() => expect(open).toHaveBeenCalled());
    expect(capture).toHaveBeenCalledWith(
      expect.anything(),
      expect.objectContaining({
        format: 'png',
        width: 1080,
        height: 1920,
        result: 'tmpfile',
      }),
    );
    expect(open).toHaveBeenCalledWith(
      expect.objectContaining({
        url: 'file:///data/cache/card.png',
        type: 'image/png',
      }),
    );
    await waitFor(() =>
      expect(release).toHaveBeenCalledWith('/data/cache/card.png'),
    );
    expect(screen.queryByText(CARD_FAILED)).toBeNull();
  });

  test('a failed capture shows the notice and opens no sheet', async () => {
    capture.mockImplementation(() => Promise.reject(new Error('no bitmap')));
    await render(<Harness />);
    await fireEvent.press(screen.getByText('Share it'));
    expect(
      await screen.findByText("Couldn't make the card. Try again."),
    ).toBeTruthy();
    expect(open).not.toHaveBeenCalled();
  });

  test('a cancelled sheet shows nothing', async () => {
    open.mockImplementation(() =>
      Promise.resolve({ success: false, message: 'User did not share' }),
    );
    await render(<Harness />);
    await fireEvent.press(screen.getByText('Share it'));
    await waitFor(() => expect(release).toHaveBeenCalled());
    expect(screen.queryByText(CARD_FAILED)).toBeNull();
  });
});

test('a share sheet failure other than a cancel shows the notice', async () => {
  open.mockImplementation(() => Promise.reject(new Error('no share target')));
  await render(<Harness />);
  await fireEvent.press(screen.getByText('Share it'));
  expect(await screen.findByText(CARD_FAILED)).toBeTruthy();
  await waitFor(() => expect(release).toHaveBeenCalled());
});

describe('entry points', () => {
  const mocks = (path: string) => {
    switch (path) {
      case '/buildings':
        return [{ id: 7, name: 'Library' }];
      case '/buildings/{id}/standings':
        return {
          building_id: 7,
          season_id: 3,
          owner: { id: 1, code: 'AC', color_hex: '#1E88E5' },
          claimed_at: '2026-11-10T10:00:00Z',
          teams: [
            { team_id: 1, ...AC },
            { team_id: 2, ...ETC },
          ],
        };
      case '/seasons/active':
        return { id: 3, starts_at: '', ends_at: '2099-12-07T00:00:00Z' };
      case '/me/season-stats':
        return {
          season_id: 3,
          team_id: 1,
          steps_verified: 2300,
          points: 2204,
          rank: 14,
        };
      case '/teams':
        return [
          { id: 1, code: 'AC', color_hex: '#1E88E5' },
          { id: 2, code: 'ETC', color_hex: '#E53935' },
        ];
      case '/me/segments':
        return { items: [], next_cursor: null };
    }
    throw new Error(path);
  };
  beforeEach(() => {
    apiMock.mockImplementation(async (_m: string, path: string) => mocks(path));
  });

  test('Building: Share standings appears after load and shares a PNG', async () => {
    await render(
      <BuildingScreen
        {...({ route: { params: { buildingId: 7 } }, navigation } as any)}
      />,
    );
    await fireEvent.press(await screen.findByText('Share standings'));
    await waitFor(() => expect(open).toHaveBeenCalled());
    expect(open.mock.calls[0][0].type).toBe('image/png');
    expect(capture).toHaveBeenCalled();
  });

  test('You: Share my season shares a PNG', async () => {
    await render(<YouScreen {...({ navigation } as any)} />);
    await fireEvent.press(await screen.findByText('Share my season'));
    await waitFor(() => expect(open).toHaveBeenCalled());
    expect(open.mock.calls[0][0].type).toBe('image/png');
  });

  test('flip banner: Share shares a PNG', async () => {
    FloorSensors as unknown as object;
    await render(<FlipBanner />);
    await act(async () => {});
    const hook = useGameEvents as jest.Mock;
    await act(async () =>
      hook.mock.calls[hook.mock.calls.length - 1][0]({
        type: 'building_flipped',
        building_id: 7,
        from_team: 'AC',
        to_team: 'ETC',
        at: '2026-11-29T14:02:00Z',
      }),
    );
    await fireEvent.press(await screen.findByText('Share'));
    await waitFor(() => expect(open).toHaveBeenCalled());
    expect(open.mock.calls[0][0].type).toBe('image/png');
  });
});
