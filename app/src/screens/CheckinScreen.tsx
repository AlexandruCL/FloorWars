import { useRef, useState } from 'react';
import {
  ActivityIndicator,
  Linking,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { api, ApiError } from '../api/client';
import { setActiveCheckin, useActiveCheckin } from '../checkin/active';
import { DeviceError, type CheckinDeps } from '../checkin/deps';
import { deviceLibs } from '../checkin/deviceLibs';
import { PickCheckin } from '../checkin/PickCheckin';
import { parseQrPayload } from '../checkin/qr';
import {
  errorKind,
  failureText,
  unlockFor,
  type Checkin,
  type Phase,
} from '../checkin/state';
import type { MainStackParamList } from '../navigation/types';
import {
  Body,
  Button,
  colors,
  ErrorText,
  Heading,
  Screen,
  type,
} from '../ui/parts';

type Props = NativeStackScreenProps<MainStackParamList, 'Checkin'> & {
  deps?: CheckinDeps;
};

// Null when unknown: GET /buildings may not exist on the server yet.
async function buildingName(id: number): Promise<string | null> {
  try {
    const all = await api('get', '/buildings');
    return all.find(b => b.id === id)?.name ?? null;
  } catch {
    // The check-in already succeeded; a missing name must not turn it into an error.
    return null;
  }
}

export function CheckinScreen({ navigation, deps = deviceLibs }: Props) {
  const [phase, setPhase] = useState<Phase>({ name: 'idle' });
  const [picking, setPicking] = useState(false);
  const here = useActiveCheckin(navigation);
  const { bottom } = useSafeAreaInsets();
  // The scanner fires on every frame that holds a code; only the first one counts.
  const busy = useRef(false);

  const fail = (e: unknown) => {
    busy.current = false;
    setPhase({
      name: 'error',
      kind: errorKind(e, 'qr'),
      method: 'qr',
      unlockMs: unlockFor(e, here?.switch_locked_until_ms),
    });
  };
  // Success: back on Climb, where the building's windows light up (DESIGN.md section 10).
  const done = () => navigation.navigate('Tabs', { screen: 'Climb' });

  const submit = async (body: { method: 'qr'; qr_token: string }) => {
    setPhase({ name: 'submitting' });
    try {
      const checkin: Checkin = await api('post', '/checkins', { body });
      const name = await buildingName(checkin.building_id);
      await setActiveCheckin(checkin, name);
      busy.current = false;
      done();
    } catch (e) {
      fail(e);
    }
  };

  const startScan = async () => {
    try {
      if (!(await deps.requestCameraPermission())) {
        return fail(new DeviceError('denied'));
      }
    } catch (e) {
      return fail(e);
    }
    busy.current = false;
    setPhase({ name: 'scanning' });
  };

  const onScan = (raw: string) => {
    if (busy.current) {
      return;
    }
    const parsed = parseQrPayload(raw);
    if (!parsed.ok) {
      return; // Not one of ours (a poster, a menu): keep looking.
    }
    busy.current = true;
    if (parsed.expired) {
      return fail(
        new ApiError(403, { type: 'urn:floorwars:problem:qr-expired' }),
      );
    }
    submit({ method: 'qr', qr_token: parsed.token });
  };

  const { ScannerView } = deps;
  // Full-screen dark camera with one line (DESIGN.md section 10).
  if (phase.name === 'scanning') {
    return (
      <View style={styles.cameraScreen}>
        <ScannerView onScan={onScan} />
        <View style={[styles.cameraBar, { paddingBottom: 16 + bottom }]}>
          <Text style={styles.cameraLine}>
            Point the camera at the code by the entrance.
          </Text>
          <Button
            title="Cancel"
            variant="text"
            onPress={() => setPhase({ name: 'idle' })}
          />
        </View>
      </View>
    );
  }
  const pick = (
    <Button
      title="Pick a building"
      variant="text"
      onPress={() => setPicking(true)}
    />
  );
  return (
    <Screen>
      {phase.name === 'idle' && (
        <>
          <Body>
            Scan the code at the building entrance. No code in sight? Pick a
            building instead.
          </Body>
          <Button title="Scan entrance code" onPress={startScan} />
          {pick}
        </>
      )}
      {phase.name === 'submitting' && (
        <>
          <ActivityIndicator
            accessibilityLabel="Checking in"
            color={colors.chalk}
            size="large"
          />
          <Body>Checking in...</Body>
        </>
      )}
      {phase.name === 'error' && (
        <>
          <Heading>Not checked in</Heading>
          <ErrorText message={failureText(phase.kind, phase.unlockMs)} />
          {phase.kind === 'denied' && (
            <Button
              title="Open settings"
              onPress={() => Linking.openSettings()}
            />
          )}
          <Button
            title="Scan again"
            variant={phase.kind === 'denied' ? 'text' : 'primary'}
            onPress={startScan}
          />
          {pick}
        </>
      )}
      <PickCheckin
        visible={picking}
        here={here}
        onClose={() => setPicking(false)}
        onDone={() => {
          setPicking(false);
          done();
        }}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  cameraScreen: { flex: 1, backgroundColor: colors.night },
  cameraBar: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    alignItems: 'center',
    gap: 4,
    paddingTop: 16,
    paddingHorizontal: 16,
    backgroundColor: colors.night,
  },
  cameraLine: { ...type.body, color: colors.chalk, textAlign: 'center' },
});
