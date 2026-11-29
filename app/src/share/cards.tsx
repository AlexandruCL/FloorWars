import type { ReactNode } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { BuildingDrawing } from '../standings/BuildingDrawing';
import { standingsOrder } from '../standings/facade';
import { fightLine, pointsText } from '../standings/fight';
import {
  FLOOR_EQUIVALENT_LABEL,
  floorEquivalent,
} from '../scoring/floorEquivalent';
import { colors, fonts, TeamTag, type } from '../ui/parts';

// The share cards (DESIGN.md sections 5 to 10). Each is laid out at 360 x 640 dp (9:16) and
// captured at 1080 x 1920 px. They carry no e-mail, user id or device id: only what the
// standings and the season figures already show to every player.
export const CARD_W = 360;
export const CARD_H = 640;
const PAD = 16;
const INNER = CARD_W - 2 * PAD;

type Team = { code: string; color_hex: string; points: number };

function Frame({ children, foot }: { children: ReactNode; foot: string }) {
  return (
    <View style={styles.card} collapsable={false}>
      <Text style={styles.wordmark}>FloorWars</Text>
      <View style={styles.body}>{children}</View>
      <Text style={styles.foot} numberOfLines={2}>
        {foot}
      </Text>
    </View>
  );
}

export function StandingsCard({
  buildingId,
  name,
  teams,
  owner,
}: {
  buildingId: number;
  name: string;
  teams: Team[];
  owner: string | null;
}) {
  const ordered = standingsOrder(teams, owner);
  const total = ordered.reduce((s, t) => s + t.points, 0);
  return (
    <Frame foot="Points from verified climbs in the last 7 days.">
      <BuildingDrawing
        buildingId={buildingId}
        teams={ordered}
        owner={owner}
        name={name}
        width={INNER}
        height={236}
      />
      <Text style={styles.title} numberOfLines={3}>
        {name}
      </Text>
      <Text style={styles.sub}>
        {owner ? `Owned by ${owner}` : 'Nobody owns it yet'}
      </Text>
      {ordered.length === 0 ? (
        <Text style={styles.line}>{fightLine([], owner)}</Text>
      ) : (
        <View style={styles.rows}>
          {ordered.slice(0, 3).map(t => (
            <View key={t.code} style={styles.row}>
              <View style={styles.tagCol}>
                <TeamTag code={t.code} color={t.color_hex} />
              </View>
              <Text style={styles.points}>{pointsText(t.points)}</Text>
              <Text style={styles.share}>
                {`${total > 0 ? Math.round((t.points / total) * 100) : 0}%`}
              </Text>
            </View>
          ))}
        </View>
      )}
    </Frame>
  );
}

export function SeasonCard({
  team,
  steps,
  points,
  rankText,
  seasonLine,
}: {
  team: { code: string; color_hex: string };
  steps: number;
  points: number;
  rankText: string | null;
  seasonLine: string;
}) {
  return (
    <Frame foot={seasonLine}>
      <View style={styles.jersey}>
        <TeamTag code={team.code} color={team.color_hex} size="jersey" />
        <Text style={styles.sub}>{`Climbing for ${team.code}`}</Text>
      </View>
      <View>
        <Text style={styles.numeral}>{floorEquivalent(steps)}</Text>
        <Text style={styles.sub}>{FLOOR_EQUIVALENT_LABEL}</Text>
      </View>
      <View style={styles.figures}>
        <View style={styles.figure}>
          <Text style={styles.number}>{points.toLocaleString('en-US')}</Text>
          <Text style={styles.sub}>{points === 1 ? 'point' : 'points'}</Text>
        </View>
        {rankText !== null && (
          <View style={styles.figure}>
            <Text style={styles.number}>{rankText}</Text>
            <Text style={styles.sub}>in Players</Text>
          </View>
        )}
      </View>
    </Frame>
  );
}

// The drawing in the new owner's colours: one team, every lit window theirs.
export function FlipCard({
  buildingId,
  name,
  to,
  at,
}: {
  buildingId: number;
  name: string;
  to: { code: string; color_hex: string };
  at: number;
}) {
  const when = new Date(at);
  const time = `${when.toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'long',
  })}, ${when.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
  return (
    <Frame foot={time}>
      <BuildingDrawing
        buildingId={buildingId}
        teams={[{ ...to, points: 1 }]}
        owner={to.code}
        name={name}
        width={INNER}
        height={300}
      />
      <View style={styles.took}>
        <TeamTag code={to.code} color={to.color_hex} size="medium" />
        <Text style={styles.title} numberOfLines={5}>
          {`${to.code} took ${name}`}
        </Text>
      </View>
    </Frame>
  );
}

const styles = StyleSheet.create({
  card: {
    width: CARD_W,
    height: CARD_H,
    backgroundColor: colors.night,
    padding: PAD,
    paddingTop: 28,
  },
  wordmark: {
    fontFamily: fonts.display,
    fontSize: 32,
    lineHeight: 32,
    color: colors.chalk,
  },
  body: { flex: 1, justifyContent: 'center', gap: 12 },
  foot: { ...type.meta, color: colors.chalkDim },
  title: {
    fontFamily: fonts.display,
    fontSize: 30,
    lineHeight: 32,
    color: colors.chalk,
  },
  sub: { ...type.meta, color: colors.chalkDim },
  line: { ...type.body, fontSize: 15, lineHeight: 21 },
  rows: { gap: 6 },
  row: { flexDirection: 'row', alignItems: 'center', minHeight: 36 },
  tagCol: { flex: 1, flexDirection: 'row' },
  points: {
    ...type.label,
    fontVariant: ['tabular-nums'],
    width: 110,
    textAlign: 'right',
  },
  share: {
    ...type.label,
    color: colors.chalkDim,
    fontVariant: ['tabular-nums'],
    width: 52,
    textAlign: 'right',
  },
  jersey: { gap: 8, alignItems: 'flex-start' },
  numeral: {
    fontFamily: fonts.stencil,
    fontSize: 132,
    lineHeight: 124,
    color: colors.chalk,
  },
  figures: { flexDirection: 'row', gap: 32 },
  figure: { gap: 4 },
  number: {
    fontFamily: fonts.display,
    fontSize: 40,
    lineHeight: 40,
    color: colors.chalk,
  },
  took: { gap: 10, alignItems: 'flex-start' },
});
