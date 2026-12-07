import type { ReactElement } from 'react';
import { Image, Pressable, StyleSheet } from 'react-native';
import { cameraPalette } from '../theme/tokens';

export interface LibraryTileProps {
  // The last scanned photo, so the tile previews what the library holds; null shows a plain tile.
  thumbnailUri: string | null;
  onPress: () => void;
  disabled?: boolean;
}

export default function LibraryTile({
  thumbnailUri,
  onPress,
  disabled = false,
}: LibraryTileProps): ReactElement {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel="Samples and photos"
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [styles.tile, (pressed || disabled) && styles.dimmed]}
    >
      {thumbnailUri !== null ? <Image source={{ uri: thumbnailUri }} style={styles.image} /> : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  tile: {
    width: 44,
    height: 44,
    borderRadius: 8,
    borderWidth: 1.5,
    borderColor: cameraPalette.outline,
    backgroundColor: cameraPalette.capsule,
    overflow: 'hidden',
  },
  image: { width: '100%', height: '100%' },
  dimmed: { opacity: 0.5 },
});
