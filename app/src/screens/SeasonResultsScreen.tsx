import { StyleSheet, Text, View } from 'react-native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { api } from '../api/client';
import { pullToRefresh, ReadState, useRead } from '../data/useRead';
import type { MainStackParamList } from '../navigation/types';
import { pointsText } from '../standings/fight';
import { colors, Screen, TeamTag, type } from '../ui/parts';
import { ordinal } from './RanksScreen';

type Props = NativeStackScreenProps<MainStackParamList, 'SeasonResults'>;

export const RESULTS_PENDING = 'Results appear when the season closes.';

// The closed season's snapshot: every team ranked, who held each building at the close and
// how the player finished (GET /seasons/{id}/results, GET /me/season-stats).
export function SeasonResultsScreen({ route }: Props) {
  const id = Number(route.params.seasonId);
  const results = useRead(`results:${id}`, () =>
    api('get', '/seasons/{id}/results', { path: { id } }),
  );
  const stats = useRead(`stats:${id}`, () =>
    api('get', '/me/season-stats', { query: { season_id: id } }),
  );
  const teams = useRead('teams', () => api('get', '/teams'));
  const buildings = useRead('buildings', () => api('get', '/buildings'));
  const data = results.data;
  const colorOf = (teamId: number | null, code?: string) =>
    teams.data?.find(t => t.id === teamId || t.code === code)?.color_hex ??
    colors.chalkFaint;
  const finish = stats.data
    ? stats.data.rank
      ? `You finished ${ordinal(stats.data.rank)}, ${pointsText(
          stats.data.points,
        )}`
      : `You scored ${pointsText(stats.data.points)}`
    : null;

  return (
    <Screen refreshControl={pullToRefresh(results)}>
      <ReadState read={results} notFoundText={RESULTS_PENDING} />
      {data && (
        <>
          {finish && (
            <Text style={type.title} accessibilityRole="header">
              {finish}
            </Text>
          )}
          <View>
            <Text style={[type.heading, styles.section]}>Teams</Text>
            {data.teams.map(t => (
              <View
                key={t.team_id}
                style={styles.row}
                accessible
                accessibilityLabel={`${ordinal(t.rank)}, ${
                  t.code
                }, ${pointsText(t.points)}, ${t.buildings_owned} ${
                  t.buildings_owned === 1 ? 'building' : 'buildings'
                }`}
              >
                <Text style={styles.rank}>{t.rank}</Text>
                <View style={styles.grow}>
                  <TeamTag code={t.code} color={colorOf(t.team_id, t.code)} />
                </View>
                <View style={styles.figures}>
                  <Text style={styles.figure}>{pointsText(t.points)}</Text>
                  <Text style={styles.meta}>
                    {`${t.buildings_owned} ${
                      t.buildings_owned === 1 ? 'building' : 'buildings'
                    }`}
                  </Text>
                </View>
              </View>
            ))}
          </View>
          <View>
            <Text style={[type.heading, styles.section]}>Buildings</Text>
            {data.buildings.map(b => {
              const owner = data.teams.find(t => t.team_id === b.owner_team_id);
              const name =
                buildings.data?.find(x => x.id === b.building_id)?.name ??
                `Building ${b.building_id}`;
              return (
                <View
                  key={b.building_id}
                  style={styles.row}
                  accessible
                  accessibilityLabel={`${name}. ${
                    owner ? `Owned by ${owner.code}` : 'Nobody owned it'
                  }`}
                >
                  <Text style={[type.label, styles.grow]}>{name}</Text>
                  {owner ? (
                    <TeamTag
                      code={owner.code}
                      color={colorOf(owner.team_id, owner.code)}
                    />
                  ) : (
                    <Text style={styles.meta}>Nobody owned it</Text>
                  )}
                </View>
              );
            })}
          </View>
        </>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  section: { marginBottom: 4 },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 56,
    paddingVertical: 8,
    borderTopWidth: 1,
    borderTopColor: colors.hairline,
  },
  rank: {
    ...type.label,
    width: 28,
    fontVariant: ['tabular-nums'],
    color: colors.chalkDim,
  },
  grow: { flex: 1 },
  figures: { alignItems: 'flex-end' },
  figure: { ...type.label, fontVariant: ['tabular-nums'] },
  meta: { ...type.meta, color: colors.chalkDim },
});
