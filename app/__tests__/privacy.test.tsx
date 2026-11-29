import { fireEvent, render, screen } from '@testing-library/react-native';
import Share from 'react-native-share';
import { api, ApiError } from '../src/api/client';
import { setOnSessionEnded } from '../src/auth/session';
import { clearReadCache, MESSAGES } from '../src/data/useRead';
import { FloorSensors } from '../src/native/floorSensors';
import { exportFileName } from '../src/privacy/account';
import { PRIVACY_NOTICE } from '../src/privacy/notice';
import { DeleteRow, ExportRow } from '../src/privacy/PrivacyRows';
import { PrivacyScreen } from '../src/screens/PrivacyScreen';

jest.mock('../src/api/client', () => ({
  ...jest.requireActual('../src/api/client'),
  api: jest.fn(),
}));
const apiMock = api as unknown as jest.Mock;
const share = Share.open as unknown as jest.Mock;
const sensors = FloorSensors as unknown as Record<string, jest.Mock>;
const fs = jest.requireActual('fs');
// Node globals in Jest; the app tsconfig has no node types.
declare const atob: (s: string) => string;
declare const __dirname: string;

beforeEach(() => {
  jest.clearAllMocks();
  clearReadCache();
});

describe('export', () => {
  const body = { user: { email: 'ana@univ.ro', name: 'Ștefan' }, segments: [] };

  test('the file name is floorwars-export-YYYY-MM-DD in local time', () => {
    expect(exportFileName(new Date(2026, 10, 9, 23, 59))).toBe(
      'floorwars-export-2026-11-09',
    );
  });

  test('saves the body unchanged and offers it through the share sheet', async () => {
    apiMock.mockResolvedValue(body);
    await render(<ExportRow />);
    await fireEvent.press(screen.getByText('Export my data'));
    await screen.findByText('Export my data');
    expect(apiMock).toHaveBeenCalledWith('get', '/me/export');
    const opts = share.mock.calls[0][0];
    expect(opts.type).toBe('application/json');
    expect(opts.filename).toMatch(/^floorwars-export-\d{4}-\d{2}-\d{2}$/);
    const [, b64] = opts.url.split(';base64,');
    const text = decodeURIComponent(escape(atob(b64)));
    expect(JSON.parse(text)).toEqual(body);
    expect(sensors.deleteCacheFile).toHaveBeenCalledWith(
      `Download/${opts.filename}.json`,
    );
  });

  test('the cache copy is deleted when the user cancels the sheet', async () => {
    apiMock.mockResolvedValue(body);
    share.mockRejectedValueOnce(new Error('User did not share'));
    await render(<ExportRow />);
    await fireEvent.press(screen.getByText('Export my data'));
    await screen.findByText(MESSAGES.errorAction);
    expect(sensors.deleteCacheFile).toHaveBeenCalledTimes(1);
  });

  test.each([
    [
      'no network',
      new TypeError('Network request failed'),
      MESSAGES.offlineAction,
    ],
    ['a 5xx', new ApiError(503, {}), MESSAGES.errorAction],
    ['a 429', new ApiError(429, {}, 30), MESSAGES.exportLimit],
  ])('%s shows the shared wording and shares nothing', async (_n, e, text) => {
    apiMock.mockRejectedValue(e);
    await render(<ExportRow />);
    await fireEvent.press(screen.getByText('Export my data'));
    expect(await screen.findByText(text)).toBeTruthy();
    expect(share).not.toHaveBeenCalled();
  });
});

describe('delete account', () => {
  const ended = jest.fn();
  beforeEach(() => setOnSessionEnded(ended));
  afterEach(() => setOnSessionEnded(undefined));

  async function openSheet() {
    await render(<DeleteRow />);
    await fireEvent.press(screen.getByText('Delete my account'));
    expect(await screen.findByText('Delete your account?')).toBeTruthy();
    expect(
      screen.getByText(
        'Your climbs, points and team membership are removed for good. Climbs not uploaded yet are lost.',
      ),
    ).toBeTruthy();
    await fireEvent.press(screen.getByText('Delete account'));
  }

  test('on 204 the outbox and realtime state are cleared after the call, then sign-in', async () => {
    apiMock.mockResolvedValue(undefined);
    await openSheet();
    await screen.findByText('Delete your account?');
    await jest.requireActual('react').act(async () => {});
    expect(apiMock).toHaveBeenCalledWith('delete', '/me');
    expect(sensors.clearPending).toHaveBeenCalled();
    expect(sensors.clearRealtime).toHaveBeenCalled();
    const order = (m: jest.Mock) => m.mock.invocationCallOrder[0];
    expect(order(apiMock)).toBeLessThan(order(sensors.clearPending));
    expect(order(sensors.clearPending)).toBeLessThan(
      order(sensors.clearRealtime),
    );
    expect(ended).toHaveBeenCalledTimes(1);
  });

  test.each([
    [
      'no network',
      new TypeError('Network request failed'),
      MESSAGES.offlineAction,
    ],
    ['a 503', new ApiError(503, {}), MESSAGES.errorAction],
  ])('%s keeps the sheet and clears nothing', async (_n, e, text) => {
    apiMock.mockRejectedValue(e);
    await openSheet();
    expect(await screen.findByText(text)).toBeTruthy();
    expect(screen.getByText('Delete your account?')).toBeTruthy();
    expect(sensors.clearPending).not.toHaveBeenCalled();
    expect(sensors.clearRealtime).not.toHaveBeenCalled();
    expect(ended).not.toHaveBeenCalled();
  });

  test('Cancel closes the sheet without calling the server', async () => {
    await render(<DeleteRow />);
    await fireEvent.press(screen.getByText('Delete my account'));
    await fireEvent.press(await screen.findByText('Cancel'));
    expect(apiMock).not.toHaveBeenCalled();
    expect(screen.queryByText('Delete your account?')).toBeNull();
  });
});

describe('privacy notice', () => {
  test('the screen renders every section', async () => {
    await render(<PrivacyScreen />);
    for (const s of PRIVACY_NOTICE) {
      expect(screen.getByText(s.heading)).toBeTruthy();
      expect(screen.getByText(s.body)).toBeTruthy();
    }
  });

  test('docs/privacy.md holds the same text', () => {
    const md = fs.readFileSync(`${__dirname}/../../docs/privacy.md`, 'utf8');
    for (const s of PRIVACY_NOTICE) {
      expect(md).toContain(`## ${s.heading}`);
      expect(md).toContain(s.body);
    }
  });
});
