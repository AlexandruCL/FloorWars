import { StyleSheet, Text, View } from 'react-native';
import { PRIVACY_NOTICE } from '../privacy/notice';
import { Body, Screen, type } from '../ui/parts';

// The same text as docs/privacy.md. Reached from You and from the sign-in consent line.
export function PrivacyScreen() {
  return (
    <Screen>
      {PRIVACY_NOTICE.map(s => (
        <View key={s.heading} style={styles.section}>
          <Text style={type.label} accessibilityRole="header">
            {s.heading}
          </Text>
          <Body>{s.body}</Body>
        </View>
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({ section: { gap: 4 } });
