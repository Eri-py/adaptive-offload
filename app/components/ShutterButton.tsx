import type { ReactElement } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { cameraPalette } from '../theme/tokens';

export interface ShutterButtonProps {
  onPress: () => void;
  disabled?: boolean;
}

// A 72pt ring with an inner disc, the system camera's own size. Pressing shrinks the disc.
export default function ShutterButton({
  onPress,
  disabled = false,
}: ShutterButtonProps): ReactElement {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel="Detect"
      disabled={disabled}
      onPress={onPress}
      style={[styles.ring, disabled && styles.disabled]}
    >
      {({ pressed }) => <View style={[styles.disc, pressed && styles.discPressed]} />}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  ring: {
    width: 72,
    height: 72,
    borderRadius: 36,
    borderWidth: 4,
    borderColor: cameraPalette.white,
    padding: 4,
  },
  disc: { flex: 1, borderRadius: 32, backgroundColor: cameraPalette.white },
  discPressed: { transform: [{ scale: 0.88 }] },
  disabled: { opacity: 0.4 },
});
