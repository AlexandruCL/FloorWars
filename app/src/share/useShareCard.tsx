import {
  type ReactElement,
  useCallback,
  useEffect,
  useRef,
  useState,
} from 'react';
import { type HostInstance, StyleSheet, View } from 'react-native';
import Share from 'react-native-share';
import { captureRef, releaseCapture } from 'react-native-view-shot';
import { Button, Notice } from '../ui/parts';
import { CARD_H, CARD_W } from './cards';

export const CARD_FAILED = "Couldn't make the card. Try again.";

const nextFrames = () =>
  new Promise<void>(r =>
    requestAnimationFrame(() => requestAnimationFrame(() => r())),
  );

// Capture one card as a 1080 x 1920 PNG, open the share sheet, delete the file afterwards. The
// card is only mounted (off screen) while it is being captured. A null
// card means its data has not loaded: no button.
export function useShareCard(card: ReactElement | null) {
  const ref = useRef<HostInstance>(null);
  const live = useRef(true);
  const [capturing, setCapturing] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);

  useEffect(() => {
    if (!capturing) {
      return;
    }
    (async () => {
      let uri: string | null = null;
      try {
        await nextFrames();
        uri = await captureRef(ref, {
          format: 'png',
          result: 'tmpfile',
          width: 1080,
          height: 1920,
        });
      } catch {
        live.current && setFailed(true);
      }
      live.current && setCapturing(false);
      if (uri === null) {
        return;
      }
      try {
        // A cancelled sheet resolves with success false and shows nothing.
        await Share.open({
          url: uri.startsWith('file://') ? uri : `file://${uri}`,
          type: 'image/png',
          failOnCancel: false,
        });
      } catch {
        live.current && setFailed(true);
      } finally {
        releaseCapture(uri);
      }
    })();
  }, [capturing]);

  const share = useCallback(() => {
    setFailed(false);
    setCapturing(true);
  }, []);

  return {
    ready: card !== null,
    busy: capturing,
    share,
    // Place anywhere that is not clipped; ScrollView does not clip by default.
    host:
      capturing && card ? (
        <View
          ref={ref}
          collapsable={false}
          pointerEvents="none"
          style={styles.offscreen}
        >
          {card}
        </View>
      ) : null,
    notice: failed ? <Notice kind="bad" message={CARD_FAILED} /> : null,
  };
}

export type ShareCard = ReturnType<typeof useShareCard>;

// Hidden until the card's data has loaded.
export function ShareButton({
  card,
  title,
}: {
  card: ShareCard;
  title: string;
}) {
  return card.ready ? (
    <Button
      title={title}
      variant="text"
      busy={card.busy}
      onPress={card.share}
    />
  ) : null;
}

const styles = StyleSheet.create({
  offscreen: {
    position: 'absolute',
    left: -2 * CARD_W,
    top: 0,
    width: CARD_W,
    height: CARD_H,
  },
});
