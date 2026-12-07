import { useMemo } from 'react';
import type { ReactElement, ReactNode } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { SourceKind } from '../services/explain';
import { metrics, tabularNums, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';
import SourceTag from './SourceTag';

export type Tone = 'default' | 'good' | 'bad';
export type TagTone = 'neutral' | 'tint' | 'good' | 'bad' | 'warn';

export interface RowTag {
  label: string;
  tone: TagTone;
}

export interface ListRowProps {
  // The first row in a section has no hairline above it; every later row does.
  isFirst?: boolean;
  // Plain regular-weight label on the left.
  label?: string;
  // Semibold title; with `subtitle` the row stacks them (same size, weight and colour differ).
  title?: string;
  titleTone?: Tone;
  subtitle?: string;
  // Right-hand value; `strong` is the label colour at semibold.
  value?: string;
  valueTone?: Tone | 'strong';
  tag?: RowTag;
  // Where the figure came from, shown beside the label.
  source?: SourceKind | null;
  // A glyph before the label; the hairline then starts after it.
  leading?: ReactNode;
  // Struck through in tertiary: what did not run.
  skipped?: boolean;
  trailing?: ReactNode;
  onPress?: () => void;
  disabled?: boolean;
}

// Where the hairline starts when a 28pt glyph leads: at the label text, as in the mockup.
const LEADING_SEPARATOR_INSET = 60;

export default function ListRow({
  isFirst = false,
  label,
  title,
  titleTone = 'default',
  subtitle,
  value,
  valueTone,
  tag,
  source = null,
  leading,
  skipped = false,
  trailing,
  onPress,
  disabled = false,
}: ListRowProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const toneColor: Record<Tone, string> = {
    default: theme.label,
    good: theme.green,
    bad: theme.red,
  };
  const tagBackground: Record<TagTone, string> = {
    neutral: theme.fillTertiary,
    tint: theme.tagTint,
    good: theme.tagGood,
    bad: theme.tagBad,
    warn: theme.tagWarn,
  };
  const tagColor: Record<TagTone, string> = {
    neutral: theme.labelSecondary,
    tint: theme.blue,
    good: theme.green,
    bad: theme.red,
    warn: theme.orange,
  };
  const valueColor =
    valueTone === undefined
      ? theme.labelSecondary
      : valueTone === 'strong' || valueTone === 'default'
        ? theme.label
        : toneColor[valueTone];
  const stacked = subtitle !== undefined;

  const content = (
    <View style={[styles.row, stacked && styles.rowStacked]}>
      {isFirst ? null : (
        <View
          style={[styles.separator, leading !== undefined && { left: LEADING_SEPARATOR_INSET }]}
        />
      )}
      {stacked ? (
        <>
          <Text style={[styles.title, { color: toneColor[titleTone] }]}>{title}</Text>
          <Text style={styles.subtitle}>{subtitle}</Text>
        </>
      ) : (
        <>
          {leading}
          <View style={styles.labelBox}>
            {label !== undefined ? (
              <Text style={[styles.label, skipped && styles.skipped]}>{label}</Text>
            ) : null}
            {title !== undefined ? (
              <Text style={[styles.title, { color: toneColor[titleTone] }]}>{title}</Text>
            ) : null}
            {source !== null ? <SourceTag source={source} /> : null}
          </View>
          {value !== undefined ? (
            <Text
              style={[styles.value, { color: valueColor }, valueTone === 'strong' && styles.strong]}
            >
              {value}
            </Text>
          ) : null}
          {tag !== undefined ? (
            <Text
              style={[
                styles.tag,
                { backgroundColor: tagBackground[tag.tone], color: tagColor[tag.tone] },
              ]}
            >
              {tag.label}
            </Text>
          ) : null}
          {trailing}
        </>
      )}
    </View>
  );

  if (onPress === undefined) return content;
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => pressed && styles.pressed}
    >
      {content}
    </Pressable>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    row: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: metrics.rowGap,
      minHeight: metrics.minRowHeight,
      paddingVertical: metrics.rowPaddingVertical,
      paddingHorizontal: metrics.sideMargin,
    },
    rowStacked: {
      flexDirection: 'column',
      alignItems: 'stretch',
      gap: 2,
      paddingTop: 10,
      paddingBottom: 12,
    },
    separator: {
      position: 'absolute',
      top: 0,
      left: metrics.separatorInset,
      right: 0,
      height: metrics.hairline,
      backgroundColor: theme.separator,
    },
    // The label and its source tag wrap together on narrow widths.
    labelBox: { flex: 1, flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6 },
    label: { ...type.body, color: theme.label },
    skipped: { color: theme.labelTertiary, textDecorationLine: 'line-through' },
    title: { ...type.headline },
    subtitle: { ...type.body, ...tabularNums, color: theme.labelSecondary },
    value: { ...type.body, ...tabularNums },
    strong: { fontWeight: type.headline.fontWeight },
    tag: {
      ...type.caption2,
      ...tabularNums,
      paddingHorizontal: 8,
      paddingVertical: 3,
      borderRadius: metrics.tagRadius,
      overflow: 'hidden',
    },
    pressed: { opacity: 0.4 },
  });
