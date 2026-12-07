import type { ReactElement } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { cameraPalette, metrics, type } from '../theme/tokens';

export interface CameraPermissionNoticeProps {
  // False once iOS will no longer show the prompt; the only way back is Settings.
  canAskAgain: boolean;
  onAllow: () => void;
  onOpenSettings: () => void;
}

// Stands in for the viewfinder when the camera is off; samples and the library still scan.
export default function CameraPermissionNotice({
  canAskAgain,
  onAllow,
  onOpenSettings,
}: CameraPermissionNoticeProps): ReactElement {
  return (
    <View style={styles.root}>
      <Text style={styles.title}>Camera access is off</Text>
      <Text style={styles.body}>
        Allow the camera to detect objects in what you photograph. Samples and your photo library
        still work without it.
      </Text>
      <Pressable
        accessibilityRole="button"
        onPress={canAskAgain ? onAllow : onOpenSettings}
        style={({ pressed }) => [styles.button, pressed && styles.pressed]}
      >
        <Text style={styles.buttonLabel}>{canAskAgain ? 'Allow camera' : 'Open Settings'}</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  root: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 40,
    gap: 10,
    backgroundColor: cameraPalette.black,
  },
  title: { ...type.title2, color: cameraPalette.white, textAlign: 'center' },
  body: { ...type.footnote, color: cameraPalette.hint, textAlign: 'center' },
  button: {
    marginTop: 14,
    minHeight: metrics.buttonHeight,
    paddingHorizontal: 28,
    borderRadius: metrics.buttonRadius,
    justifyContent: 'center',
    backgroundColor: cameraPalette.blue,
  },
  buttonLabel: { ...type.headline, color: cameraPalette.white },
  pressed: { opacity: 0.7 },
});
