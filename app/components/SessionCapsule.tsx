import type { ReactElement } from 'react';
import { Pressable, StyleSheet, Text } from 'react-native';
import { cameraPalette, tabularNums, type } from '../theme/tokens';

export interface SessionCapsuleProps {
  scanCount: number;
  // Share of scans answered on the phone, 0 to 1.
  phoneShare: number;
  onPress: () => void;
}

// The session so far, floating over the frame; it shows the one number that makes the case.
export default function SessionCapsule({
  scanCount,
  phoneShare,
  onPress,
}: SessionCapsuleProps): ReactElement {
  const label =
    scanCount === 0
      ? 'No scans yet'
      : `${scanCount} ${scanCount === 1 ? 'scan' : 'scans'} · ${Math.round(phoneShare * 100)}% on phone`;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`This session: ${label}`}
      onPress={onPress}
      style={({ pressed }) => [styles.capsule, pressed && styles.pressed]}
    >
      <Text style={styles.text}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  capsule: {
    minHeight: 32,
    paddingHorizontal: 12,
    borderRadius: 999,
    justifyContent: 'center',
    backgroundColor: cameraPalette.capsule,
  },
  text: { ...type.footnote, ...tabularNums, fontWeight: '600', color: cameraPalette.white },
  pressed: { opacity: 0.6 },
});
