import { useMemo } from 'react';
import type { ReactElement } from 'react';
import { StyleSheet, Text } from 'react-native';
import type { SourceKind } from '../services/explain';
import { tabularNums, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';

export interface SourceTagProps {
  source: SourceKind;
}

// Where a figure came from: an estimate, a measurement, a scored sample or the test set are
// different kinds of claim, and the explainer labels each rather than presenting one kind of fact.
export default function SourceTag({ source }: SourceTagProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  return (
    <Text style={styles.tag} accessibilityLabel={`Source: ${source}`}>
      {source.toUpperCase()}
    </Text>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    tag: {
      ...type.caption2,
      ...tabularNums,
      color: theme.labelSecondary,
      backgroundColor: theme.fillTertiary,
      paddingHorizontal: 6,
      paddingVertical: 2,
      borderRadius: 5,
      overflow: 'hidden',
    },
  });
