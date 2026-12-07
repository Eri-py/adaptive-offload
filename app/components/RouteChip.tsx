import type { ReactElement } from 'react';
import { StyleSheet, Text } from 'react-native';
import type { RouteChipContent, Tone } from '../services/explain';
import { tabularNums, type } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';

export interface RouteChipProps {
  chip: RouteChipContent;
}

// Green: no server call. Blue: the server answered. Orange: the app answered but could not afford
// a second opinion. There is no fourth state.
export default function RouteChip({ chip }: RouteChipProps): ReactElement {
  const theme = useTheme();
  const color: Record<Tone, { text: string; background: string }> = {
    phone: { text: theme.green, background: theme.tagGood },
    server: { text: theme.blue, background: theme.tagTint },
    kept: { text: theme.orange, background: theme.tagWarn },
  };
  const { text, background } = color[chip.tone];
  return (
    <Text style={[styles.chip, { color: text, backgroundColor: background }]}>{chip.label}</Text>
  );
}

const styles = StyleSheet.create({
  chip: {
    ...type.footnote,
    ...tabularNums,
    fontWeight: '600',
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 999,
    overflow: 'hidden',
  },
});
