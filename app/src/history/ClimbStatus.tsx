import { StyleSheet, Text, View } from 'react-native';
import { Pictogram, type PictogramName } from '../ui/Pictogram';
import { Button, colors, ErrorText, fonts, type } from '../ui/parts';
import type { SegmentRecord } from './today';
import { useState } from 'react';
import { api, ApiError } from '../api/client';

const STATUS: Record<
  SegmentRecord['status'],
  { word: string; icon: PictogramName; color: string }
> = {
  verified: { word: 'Counted', icon: 'check', color: colors.ok },
  pending: { word: 'Pending', icon: 'pending', color: colors.chalkDim },
  rejected: { word: 'Not counted', icon: 'cross', color: colors.bad },
};

// "86 steps, 12.4 m up"; "1 step" for exactly one.
export const climbDetail = (s: SegmentRecord) =>
  `${s.steps.toLocaleString('en-US')} ${
    s.steps === 1 ? 'step' : 'steps'
  }, ${s.ascent_m.toFixed(1)} m up`;

// A climb's status as a pictogram and a word, so it never rests on colour alone.
export function ClimbStatus({ item }: { item: SegmentRecord }) {
  const s = STATUS[item.status];
  return (
    <View style={styles.status}>
      <Pictogram name={s.icon} size={16} color={s.color} />
      <Text style={[styles.word, { color: s.color }]}>{s.word}</Text>
    </View>
  );
}

export const statusWord = (item: SegmentRecord) => STATUS[item.status].word;

const styles = StyleSheet.create({
  status: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  word: { fontFamily: fonts.semibold, fontSize: 13, lineHeight: 18 },
});

// "Was this a stair climb?" under a History row (W6-1): ground truth for the evaluation.
// Not queued in the outbox: a failed save says so and keeps the buttons.
export function StairsAnswer({ item }: { item: SegmentRecord }) {
  const [answer, setAnswer] = useState(item.is_stairs ?? null);
  const [asking, setAsking] = useState(answer === null);
  const [saving, setSaving] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  const save = async (is_stairs: boolean) => {
    setSaving(is_stairs);
    setError(null);
    try {
      await api('put', '/me/segments/{segment_id}/label', {
        path: { segment_id: item.id },
        body: { is_stairs },
      });
      setAnswer(is_stairs);
      setAsking(false);
    } catch (e) {
      setError(
        e instanceof ApiError && e.status === 404
          ? 'This climb is no longer on the server.'
          : "Couldn't save your answer. Try again.",
      );
    } finally {
      setSaving(null);
    }
  };
  return (
    <View>
      {asking ? (
        <View style={answerStyles.line}>
          <Text style={answerStyles.text}>Was this a stair climb?</Text>
          {[true, false].map(value => (
            <Button
              key={String(value)}
              variant="text"
              title={value ? 'Yes' : 'No'}
              onPress={() => save(value)}
              busy={saving === value}
              disabled={saving !== null && saving !== value}
            />
          ))}
        </View>
      ) : (
        <View style={answerStyles.line}>
          <Text style={answerStyles.text} accessibilityLiveRegion="polite">
            {answer ? 'You said: stairs' : 'You said: not stairs'}
          </Text>
          <Button
            variant="text"
            title="Change"
            onPress={() => setAsking(true)}
          />
        </View>
      )}
      <ErrorText message={error} />
    </View>
  );
}

const answerStyles = StyleSheet.create({
  line: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    gap: 8,
  },
  text: { ...type.meta, color: colors.chalkDim },
});
