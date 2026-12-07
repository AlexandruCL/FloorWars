import { fireEvent, render, screen } from '@testing-library/react-native';
import { api, ApiError } from '../src/api/client';
import { clearReadCache, clock, MESSAGES } from '../src/data/useRead';
import { reasonText } from '../src/history/reasons';
import { localMidnight, todayFigures, todayText } from '../src/history/today';
import { FloorSensors } from '../src/native/floorSensors';
import { dayLabel, HistoryScreen } from '../src/screens/HistoryScreen';
import { HomeScreen } from '../src/screens/HomeScreen';

jest.mock('../src/api/client', () => ({
  ...jest.requireActual('../src/api/client'),
  api: jest.fn(),
}));
const apiMock = api as unknown as jest.Mock;
const native = FloorSensors as unknown as Record<string, jest.Mock>;

const NOW = new Date(2026, 10, 17, 15, 30).getTime(); // local time on purpose
const MIDNIGHT = new Date(2026, 10, 17, 0, 0, 0, 0).getTime();
const seg = (over: Record<string, unknown> = {}) => ({
  id: String(Math.random()),
  checkin_id: 'c',
  started_at: new Date(NOW - 3600_000).toISOString(),
  building_id: 7,
  ascent_m: 3,
  duration_s: 20,
  vert_speed_mps: 0.15,
  steps: 18,
  stair_prob: 0.9,
  classifier_version: 'rules-1',
  status: 'verified',
  reason: null,
  steps_scored: 18,
  ...over,
});
const at = (ms: number) => new Date(ms).toISOString();
const page = (items: unknown[], next_cursor: string | null = null) => ({
  items,
  next_cursor,
});
const offline = () => Promise.reject(new TypeError('Network request failed'));

beforeEach(() => {
  jest.clearAllMocks();
  clearReadCache();
  jest.spyOn(Date, 'now').mockReturnValue(NOW);
});
afterEach(() => jest.restoreAllMocks());

describe('today figures', () => {
  test('local midnight', () => {
    expect(localMidnight(NOW)).toBe(MIDNIGHT);
  });

  test('00:00 today counts, 23:59 yesterday does not, paging stops at the first older item', async () => {
    const pages = jest
      .fn()
      .mockResolvedValueOnce(
        page(
          [
            seg({
              started_at: at(MIDNIGHT + 3600_000),
              steps_scored: 10,
              ascent_m: 1.25,
            }),
            seg({ started_at: at(MIDNIGHT), steps_scored: 5, ascent_m: 1.5 }),
          ],
          'p2',
        ),
      )
      .mockResolvedValueOnce(
        page(
          [
            seg({
              started_at: at(MIDNIGHT - 60_000),
              steps_scored: 99,
              ascent_m: 99,
            }),
            seg({ started_at: at(MIDNIGHT - 120_000), steps_scored: 99 }),
          ],
          'p3',
        ),
      );
    expect(await todayFigures(MIDNIGHT, pages)).toEqual({
      steps: 15,
      metres: 2.75,
    });
    expect(pages).toHaveBeenCalledTimes(2);
    expect(pages.mock.calls.map(c => c[0])).toEqual([undefined, 'p2']);
  });

  test('keeps paging while items are still today', async () => {
    const pages = jest
      .fn()
      .mockResolvedValueOnce(
        page([seg({ steps_scored: 1, ascent_m: 1 })], 'p2'),
      )
      .mockResolvedValueOnce(
        page([seg({ steps_scored: 2, ascent_m: 1 })], null),
      );
    expect(await todayFigures(MIDNIGHT, pages)).toEqual({
      steps: 3,
      metres: 2,
    });
  });

  test('only verified climbs count', async () => {
    const pages = jest.fn().mockResolvedValue(
      page([
        seg({ status: 'pending', steps_scored: 0, steps: 40, ascent_m: 9 }),
        seg({
          status: 'rejected',
          reason: 'speed',
          steps_scored: 0,
          steps: 40,
          ascent_m: 9,
        }),
        seg({ steps_scored: 7, ascent_m: 2 }),
      ]),
    );
    expect(await todayFigures(MIDNIGHT, pages)).toEqual({
      steps: 7,
      metres: 2,
    });
  });

  test('metres to one decimal', () => {
    expect(todayText({ steps: 12, metres: 3 })).toBe(
      'Verified today: 12 steps, 3.0 m',
    );
    expect(todayText({ steps: 0, metres: 2.349 })).toBe(
      'Verified today: 0 steps, 2.3 m',
    );
  });

  test('exactly one step is "1 step"', () => {
    expect(todayText({ steps: 1, metres: 3 })).toBe(
      'Verified today: 1 step, 3.0 m',
    );
    expect(todayText({ steps: 2, metres: 3 })).toBe(
      'Verified today: 2 steps, 3.0 m',
    );
  });
});

describe('rejection reasons', () => {
  const known: [string, string][] = [
    [
      'pressure_steps_mismatch',
      "Your steps and the height you climbed didn't match, so it didn't count as stairs.",
    ],
    ['ascent_range', 'The climb was under 2 m or over 120 m.'],
    ['steps_range', 'The step count was outside what one climb can have.'],
    ['speed', 'The height changed faster or slower than walking up stairs.'],
    ['cadence', 'Your steps came faster or slower than walking pace.'],
    ['duration', 'The climb was too short or too long to count.'],
    [
      'rate_limit',
      'You reached the limit of counted steps for now. Later climbs count again.',
    ],
    [
      'no_checkin',
      "You weren't checked in when you climbed. Check in at the building first.",
    ],
    [
      'building_mismatch',
      "The climb didn't match the building you checked in at.",
    ],
    [
      'started_at_range',
      "The climb's time is more than 7 days old or in the future. Check your phone's clock.",
    ],
    ['season_inactive', 'No season was running when you climbed.'],
    ['no_team', "You hadn't joined a team this season when you climbed."],
    [
      'stair_prob_range',
      "The app sent a value the server didn't accept. That's an app bug, not you.",
    ],
    [
      'overlap',
      'This climb overlaps one that already counted, so it counted once.',
    ],
  ];
  test.each(known)('%s', (reason, text) => {
    expect(reasonText(reason)).toBe(text);
  });
  test('unknown and missing', () => {
    expect(reasonText('brand_new')).toBe('Not counted (reason: brand_new).');
    expect(reasonText(undefined)).toBe('Not counted.');
    expect(reasonText(null)).toBe('Not counted.');
    expect(reasonText('toString')).toBe('Not counted (reason: toString).');
  });
});

describe('History screen', () => {
  let segments: (cursor?: string) => Promise<unknown>;
  beforeEach(() => {
    apiMock.mockImplementation(async (_m: string, path: string, o: any) =>
      path === '/buildings'
        ? [{ id: 7, name: 'Library' }]
        : segments(o?.query?.cursor),
    );
  });

  test('rows show time, building, steps, ascent, status and the reason', async () => {
    segments = async () =>
      page([
        seg({ id: 'a' }),
        seg({ id: 'b', status: 'pending', steps_scored: 0, building_id: 99 }),
        seg({ id: 'c', status: 'rejected', reason: 'speed', steps_scored: 0 }),
        seg({
          id: 'd',
          status: 'rejected',
          reason: undefined,
          steps_scored: 0,
        }),
      ]);
    await render(<HistoryScreen />);
    expect(await screen.findAllByText('Library')).toHaveLength(3);
    expect(screen.getByText('Building 99')).toBeTruthy();
    expect(screen.getAllByText('18 steps, 3.0 m up')).toHaveLength(4);
    expect(screen.getByText('Counted')).toBeTruthy();
    expect(screen.getByText('Pending')).toBeTruthy();
    expect(screen.getAllByText('Not counted')).toHaveLength(2);
    expect(
      screen.getByText(
        'The height changed faster or slower than walking up stairs.',
      ),
    ).toBeTruthy();
    expect(screen.getByText('Not counted.')).toBeTruthy();
    expect(apiMock).toHaveBeenCalledWith('get', '/me/segments', {
      query: { limit: 50, cursor: undefined },
    });
  });

  test('a row time stays on one line', async () => {
    segments = async () => page([seg({ id: 'a' })]);
    await render(<HistoryScreen />);
    // Hidden from screen readers: the row's label already reads the time.
    const time = await screen.findByText(clock(NOW - 3600_000), {
      includeHiddenElements: true,
    });
    expect(time.props.numberOfLines).toBe(1);
  });

  test('one climbed step reads "1 step", two read "2 steps"', async () => {
    segments = async () =>
      page([seg({ id: 'a', steps: 1 }), seg({ id: 'b', steps: 2 })]);
    await render(<HistoryScreen />);
    expect(await screen.findByText('1 step, 3.0 m up')).toBeTruthy();
    expect(screen.getByText('2 steps, 3.0 m up')).toBeTruthy();
  });

  test('fewer steps scored than climbed says so; days get headers', () => {
    const now = Date.parse('2026-11-26T12:00:00');
    expect(dayLabel(now - 3600_000, now)).toBe('Today');
    expect(dayLabel(now - 24 * 3600_000, now)).toBe('Yesterday');
    expect(dayLabel(Date.parse('2026-11-23T10:00:00'), now)).toBe(
      'Monday 23 November',
    );
  });

  test('a partly scored climb names the scored steps', async () => {
    segments = async () =>
      page([seg({ id: 'a', steps: 86, steps_scored: 80 })]);
    await render(<HistoryScreen />);
    expect(await screen.findByText('80 steps scored')).toBeTruthy();
  });

  test('the next page loads at the end of the list, once', async () => {
    segments = async (cursor?: string) =>
      cursor
        ? page([seg({ id: 'z', building_id: 99 })])
        : page([seg({ id: 'a' })], 'p2');
    await render(<HistoryScreen />);
    await screen.findByText('Library');
    await fireEvent(screen.getByTestId('history-list'), 'endReached');
    expect(await screen.findByText('Building 99')).toBeTruthy();
    await fireEvent(screen.getByTestId('history-list'), 'endReached');
    const withCursor = apiMock.mock.calls.filter(c => c[2]?.query?.cursor);
    expect(withCursor).toHaveLength(1);
    expect(withCursor[0][2].query.cursor).toBe('p2');
  });

  test('empty, offline and error states', async () => {
    segments = async () => page([]);
    await render(<HistoryScreen />);
    expect(
      await screen.findByText(
        'No climbs yet. Check in at a building and take the stairs.',
      ),
    ).toBeTruthy();
    await screen.unmount();

    clearReadCache();
    segments = offline;
    await render(<HistoryScreen />);
    expect(
      await screen.findByText(
        "Can't reach the server. Check your connection, then pull down to retry.",
      ),
    ).toBeTruthy();
    await screen.unmount();

    clearReadCache();
    segments = () => Promise.reject(new ApiError(500, {}));
    await render(<HistoryScreen />);
    expect(
      await screen.findByText(
        'Something went wrong loading this. Pull down to retry.',
      ),
    ).toBeTruthy();
  });
});

describe('Was this a stair climb?', () => {
  let put: jest.Mock;
  let items: unknown[];
  beforeEach(() => {
    put = jest.fn(async () => undefined);
    apiMock.mockImplementation(async (m: string, path: string, o: any) =>
      m === 'put'
        ? put(path, o)
        : path === '/buildings'
        ? [{ id: 7, name: 'Library' }]
        : page(items),
    );
  });
  const label = (segment_id: string, is_stairs: boolean) => [
    '/me/segments/{segment_id}/label',
    { path: { segment_id }, body: { is_stairs } },
  ];

  test('an unanswered row asks with Yes and No', async () => {
    items = [seg({ id: 'a' })];
    await render(<HistoryScreen />);
    expect(await screen.findByText('Was this a stair climb?')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Yes' })).toBeEnabled();
    expect(screen.getByRole('button', { name: 'No' })).toBeEnabled();
    expect(screen.queryByText(/You said/)).toBeNull();
  });

  test('Yes saves true and shows the answer; Change brings back the buttons for No', async () => {
    items = [seg({ id: 'a' })];
    await render(<HistoryScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Yes' }));
    expect(put).toHaveBeenLastCalledWith(...label('a', true));
    expect(await screen.findByText('You said: stairs')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Yes' })).toBeNull();

    await fireEvent.press(screen.getByRole('button', { name: 'Change' }));
    await fireEvent.press(screen.getByRole('button', { name: 'No' }));
    expect(put).toHaveBeenLastCalledWith(...label('a', false));
    expect(await screen.findByText('You said: not stairs')).toBeTruthy();
    expect(put).toHaveBeenCalledTimes(2);
  });

  test('the buttons are disabled while the answer saves', async () => {
    items = [seg({ id: 'a' })];
    let finish: () => void = () => {};
    put.mockImplementation(
      () => new Promise<void>(resolve => (finish = resolve)),
    );
    await render(<HistoryScreen />);
    // Not awaited: v14's fireEvent returns the handler's promise, which waits for the PUT.
    const pressed = fireEvent.press(
      await screen.findByRole('button', { name: 'No' }),
    );
    expect(
      await screen.findByRole('button', { name: 'No', busy: true }),
    ).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Yes' })).toBeDisabled();
    finish();
    await pressed;
    expect(await screen.findByText('You said: not stairs')).toBeTruthy();
  });

  test.each([
    ['offline', () => new TypeError('Network request failed')],
    ['a 5xx', () => new ApiError(503, {})],
  ])('%s keeps the buttons and shows the error line', async (_name, error) => {
    items = [seg({ id: 'a' })];
    put.mockRejectedValue(error());
    await render(<HistoryScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Yes' }));
    expect(
      await screen.findByText("Couldn't save your answer. Try again."),
    ).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Yes' })).toBeEnabled();
    expect(screen.getByRole('button', { name: 'No' })).toBeEnabled();
    expect(screen.queryByText(/You said/)).toBeNull();

    put.mockResolvedValue(undefined); // the retry works and clears the line
    await fireEvent.press(screen.getByRole('button', { name: 'Yes' }));
    expect(await screen.findByText('You said: stairs')).toBeTruthy();
    expect(
      screen.queryByText("Couldn't save your answer. Try again."),
    ).toBeNull();
  });

  test('a 404 says the climb is gone', async () => {
    items = [seg({ id: 'a' })];
    put.mockRejectedValue(new ApiError(404, {}));
    await render(<HistoryScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'No' }));
    expect(
      await screen.findByText('This climb is no longer on the server.'),
    ).toBeTruthy();
    expect(screen.queryByText(/You said/)).toBeNull();
  });

  test('rows loaded with an answer show it', async () => {
    items = [
      seg({ id: 'a', is_stairs: false }),
      seg({ id: 'b', is_stairs: true }),
      seg({ id: 'c', is_stairs: null }),
    ];
    await render(<HistoryScreen />);
    expect(await screen.findByText('You said: not stairs')).toBeTruthy();
    expect(screen.getByText('You said: stairs')).toBeTruthy();
    expect(screen.getAllByRole('button', { name: 'Change' })).toHaveLength(2);
    expect(screen.getAllByText('Was this a stair climb?')).toHaveLength(1);
    expect(put).not.toHaveBeenCalled();
  });
});

describe('Climb today', () => {
  const navigation = {
    navigate: jest.fn(),
    addListener: jest.fn(() => () => {}),
  };
  let segments: () => Promise<unknown>;
  beforeEach(() => {
    native.getActiveCheckin.mockResolvedValue(null);
    apiMock.mockImplementation(async (_m: string, path: string) => {
      if (path === '/me/segments') {
        return segments();
      }
      throw new TypeError('Network request failed');
    });
  });
  const show = () => render(<HomeScreen {...({ navigation } as any)} />);

  test('the figures count only verified climbs since midnight', async () => {
    segments = async () =>
      page([
        seg({ started_at: at(NOW - 1000), steps_scored: 42, ascent_m: 3 }),
        seg({ started_at: at(NOW - 2000), status: 'pending', steps_scored: 0 }),
        seg({ started_at: at(MIDNIGHT - 1000), steps_scored: 50 }),
      ]);
    await show();
    expect(await screen.findByText('42 verified steps, 3.0 m up')).toBeTruthy();
    expect(screen.getByText('2')).toBeTruthy();
  });

  test('unavailable with no cache', async () => {
    segments = offline;
    await show();
    expect(await screen.findByText(MESSAGES.offline)).toBeTruthy();
    expect(screen.queryByText(/Last updated/)).toBeNull();
  });

  test('unavailable with the cached value and its label', async () => {
    segments = async () => page([seg({ steps_scored: 12, ascent_m: 3 })]);
    await show();
    await screen.findByText('12 verified steps, 3.0 m up');
    await screen.unmount();
    segments = offline;
    await show();
    expect(
      await screen.findByText(/^Last updated .+\. Can't reach the server\.$/),
    ).toBeTruthy();
    expect(screen.getByText('12 verified steps, 3.0 m up')).toBeTruthy();
  });
});
