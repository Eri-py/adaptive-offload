import { useMemo } from 'react';
import type { ReactElement } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';

export interface StageGlyphProps {
  stage: 'phone' | 'server';
  // A skipped stage is grey: the colour says it did not run.
  skipped: boolean;
}

// The coloured square in front of a stage row: green phone, blue server, grey when skipped.
export default function StageGlyph({ stage, skipped }: StageGlyphProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const background = skipped ? theme.gray3 : stage === 'phone' ? theme.green : theme.blue;
  return (
    <View style={[styles.glyph, { backgroundColor: background }]}>
      <Text style={styles.symbol}>{stage === 'phone' ? '▣' : '☁︎'}</Text>
    </View>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    glyph: {
      width: 28,
      height: 28,
      borderRadius: 7,
      alignItems: 'center',
      justifyContent: 'center',
    },
    symbol: { fontSize: 15, color: theme.white },
  });
