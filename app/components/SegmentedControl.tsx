import { useMemo } from 'react';
import type { ReactElement } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { metrics, tabularNums, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';

export interface SegmentOption<T extends string> {
  value: T;
  label: string;
}

export interface SegmentedControlProps<T extends string> {
  options: readonly SegmentOption<T>[];
  selected: T;
  onChange: (value: T) => void;
  disabled?: boolean;
}

// The selected segment is a raised pill on a sunken track, not a tint on a flat one.
export default function SegmentedControl<T extends string>({
  options,
  selected,
  onChange,
  disabled = false,
}: SegmentedControlProps<T>): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  return (
    <View style={[styles.track, disabled && styles.disabled]} accessibilityRole="tablist">
      {options.map((option) => {
        const isSelected = option.value === selected;
        return (
          <Pressable
            key={option.value}
            accessibilityRole="tab"
            accessibilityState={{ selected: isSelected, disabled }}
            disabled={disabled}
            onPress={() => onChange(option.value)}
            style={[styles.segment, isSelected && styles.segmentSelected]}
          >
            <Text style={[styles.label, isSelected && styles.labelSelected]}>{option.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    track: {
      flexDirection: 'row',
      gap: 2,
      padding: metrics.segmentedPadding,
      marginHorizontal: metrics.sideMargin,
      borderRadius: metrics.segmentedRadius,
      backgroundColor: theme.fillTertiary,
    },
    segment: {
      flex: 1,
      alignItems: 'center',
      paddingVertical: 6,
      paddingHorizontal: 10,
      borderRadius: metrics.segmentRadius,
    },
    segmentSelected: {
      backgroundColor: theme.segmentSelected,
      shadowColor: theme.shadow,
      shadowOpacity: 0.12,
      shadowRadius: 8,
      shadowOffset: { width: 0, height: 3 },
    },
    label: { ...type.subheadline, ...tabularNums, color: theme.label },
    labelSelected: { fontWeight: '600' },
    disabled: { opacity: 0.5 },
  });
