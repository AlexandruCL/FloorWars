import { StyleSheet, View } from 'react-native';
import {
  Camera,
  useCameraDevice,
  VisionCamera,
} from 'react-native-vision-camera';
import { useBarcodeScannerOutput } from 'react-native-vision-camera-barcode-scanner';
import { Body } from '../ui/parts';
import type { CheckinDeps } from './deps';

// Not CodeScanner: it throws while Vision Camera is still loading its device list.
export function ScannerView({ onScan }: { onScan: (raw: string) => void }) {
  const device = useCameraDevice('back');
  const output = useBarcodeScannerOutput({
    barcodeFormats: ['qr-code'],
    onBarcodeScanned: codes => {
      for (const c of codes) {
        if (c.rawValue) {
          onScan(c.rawValue);
        }
      }
    },
    onError: () => {},
  });
  if (device == null) {
    return (
      <View style={styles.starting}>
        <Body>Starting camera...</Body>
      </View>
    );
  }
  return (
    <Camera
      style={StyleSheet.absoluteFill}
      isActive
      device={device}
      outputs={[output]}
    />
  );
}

const styles = StyleSheet.create({
  starting: { flex: 1, alignItems: 'center', justifyContent: 'center' },
});

export const deviceLibs: CheckinDeps = {
  ScannerView,
  requestCameraPermission: () => VisionCamera.requestCameraPermission(),
};
