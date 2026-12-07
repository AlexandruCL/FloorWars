import { useEffect, useState } from 'react';
import {
  Pressable,
  ScrollView,
  StatusBar,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
} from 'react-native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import Animated from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { api } from '../api/client';
import { clock, useRead } from '../data/useRead';
import { FloorSensors } from '../native/floorSensors';
import type { MainStackParamList } from '../navigation/types';
import { useGameEvents } from '../realtime/useGameEvents';
import { BuildingDrawing } from '../standings/BuildingDrawing';
import { pointsText } from '../standings/fight';
import { REORDER, useFlipReplay } from '../standings/useFlipReplay';
import { Button, colors, fonts, TeamTag, type } from '../ui/parts';
import { Pictogram } from '../ui/Pictogram';
import { teamTone } from '../ui/tone';

type Props = NativeStackScreenProps<MainStackParamList, 'Wall'>;

// Kotlin keeps the screen on and turns to landscape while this route has focus; the status bar
// hides with it.
function useWallMode(navigation: Props['navigation']): boolean {
  const [focused, setFocused] = useState(() => navigation.isFocused());
  useEffect(() => {
    const on = () => {
      setFocused(true);
      FloorSensors.setWallMode(true);
    };
    const off = () => {
      setFocused(false);
      FloorSensors.setWallMode(false);
    };
    const subs = [
      navigation.addListener('focus', on),
      navigation.addListener('blur', off),
    ];
    if (navigation.isFocused()) {
      on();
    }
    return () => {
      subs.forEach(remove => remove());
      FloorSensors.setWallMode(false);
    };
  }, [navigation]);
  return focused;
}

// One building on a landscape screen for a wall (W6-2): the drawing, the stacked team bar, each
// team's total and the last flip, live from the one socket.
export function WallScreen({ route, navigation }: Props) {
  const id = Number(route.params.buildingId);
  const standings = useRead(`standings:${id}`, () =>
    api('get', '/buildings/{id}/standings', { path: { id } }),
  );
  const buildings = useRead('buildings', () => api('get', '/buildings'));
  const name = buildings.data?.find(b => b.id === id)?.name ?? `Building ${id}`;
  const { data, teams, owner, replay, onEvent } = useFlipReplay(id, standings);
  const [flip, setFlip] = useState<{ team: string; at: string } | null>(null);
  const { status } = useGameEvents(e => {
    onEvent(e);
    if (e.type === 'building_flipped' && e.building_id === id) {
      setFlip({ team: e.to_team, at: e.at });
    }
  });
  const last =
    flip ??
    (owner && data?.claimed_at ? { team: owner, at: data.claimed_at } : null);
  const focused = useWallMode(navigation);
  const { width, height } = useWindowDimensions();
  const inset = useSafeAreaInsets();
  const pad = {
    paddingTop: inset.top + 24,
    paddingBottom: inset.bottom + 24,
    paddingLeft: inset.left + 32,
    paddingRight: inset.right + 32,
  };
  const drawW = Math.round(
    (width - pad.paddingLeft - pad.paddingRight - 32) * 0.45,
  );
  const drawH = height - pad.paddingTop - pad.paddingBottom;

  let body;
  if (!data) {
    body = standings.loading ? (
      <View accessibilityLabel="Loading" style={[styles.bar, styles.outline]} />
    ) : (
      <View style={styles.block} accessibilityLiveRegion="polite">
        <Text style={styles.line}>
          Standings unavailable. Check your connection.
        </Text>
        <View style={styles.retry}>
          <Button title="Retry" onPress={standings.refresh} />
        </View>
      </View>
    );
  } else if (teams.length === 0) {
    body = (
      <View style={styles.block}>
        <View style={[styles.bar, styles.outline]} />
        <Text style={styles.line}>No climbs here yet this season.</Text>
      </View>
    );
  } else {
    body = (
      <View style={styles.block}>
        <View
          style={styles.bar}
          accessibilityElementsHidden
          importantForAccessibility="no-hide-descendants"
        >
          {teams.map(t => (
            <View
              key={t.code}
              testID={`bar-${t.code}`}
              style={{
                flex: t.points,
                backgroundColor: teamTone(t.color_hex).tone,
              }}
            />
          ))}
        </View>
        <View>
          {teams.map(t => (
            <Animated.View layout={REORDER} key={t.code} style={styles.row}>
              <TeamTag code={t.code} color={t.color_hex} size="medium" />
              <Text style={styles.total}>{pointsText(t.points)}</Text>
            </Animated.View>
          ))}
        </View>
        {last && (
          <Text style={styles.line}>
            {`${last.team} took it at ${clock(Date.parse(last.at))}`}
          </Text>
        )}
      </View>
    );
  }

  return (
    <View style={[styles.fill, pad]}>
      <StatusBar hidden={focused} />
      <BuildingDrawing
        buildingId={id}
        teams={teams}
        owner={owner}
        name={name}
        width={drawW}
        height={drawH}
        unlit={!data}
        replay={replay}
      />
      <ScrollView style={styles.side} contentContainerStyle={styles.sideIn}>
        <Text style={[type.title, styles.name]} accessibilityRole="header">
          {name}
        </Text>
        {body}
        {data && status !== 'open' && (
          <View style={styles.paused} accessibilityLiveRegion="polite">
            <Pictogram name="alert" color={colors.warn} size={20} />
            <Text style={type.label}>Live updates paused</Text>
          </View>
        )}
      </ScrollView>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Close"
        onPress={() => navigation.goBack()}
        style={({ pressed }) => [
          styles.close,
          { top: inset.top + 8, right: inset.right + 8 },
          pressed && styles.pressed,
        ]}
      >
        <Pictogram name="cross" color={colors.chalkDim} />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  fill: {
    flex: 1,
    flexDirection: 'row',
    gap: 32,
    backgroundColor: colors.night,
  },
  side: { flex: 1 },
  // Room on the right for the close control.
  sideIn: { gap: 24, paddingRight: 40 },
  name: { paddingTop: 4 },
  block: { gap: 24 },
  bar: {
    flexDirection: 'row',
    gap: 2,
    height: 32,
    borderRadius: 4,
    overflow: 'hidden',
  },
  outline: { borderWidth: 1, borderColor: colors.edge },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 16,
    paddingVertical: 6,
  },
  total: {
    fontFamily: fonts.semibold,
    fontSize: 24,
    lineHeight: 28,
    color: colors.chalk,
    fontVariant: ['tabular-nums'],
  },
  line: { ...type.label, color: colors.chalkDim },
  retry: { alignSelf: 'flex-start' },
  paused: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  close: {
    position: 'absolute',
    width: 48,
    height: 48,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
  },
  pressed: { backgroundColor: colors.sunken },
});
