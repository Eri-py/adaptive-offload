import type { ReactElement, ReactNode } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { colors, metrics, tabularNums, type } from '../theme/tokens';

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
  // A measurement read in place: 22pt semibold.
  measure?: string;
  measureDim?: boolean;
  measureCaption?: string;
  // Right-hand value; `strong` is the label colour at semibold.
  value?: string;
  valueTone?: Tone | 'strong';
  tag?: RowTag;
  trailing?: ReactNode;
  onPress?: () => void;
  disabled?: boolean;
}

const TONE_COLOR: Record<Tone, string> = {
  default: colors.label,
  good: colors.green,
  bad: colors.red,
};

const TAG_BACKGROUND: Record<TagTone, string> = {
  neutral: colors.fillTertiary,
  tint: colors.tagTint,
  good: colors.tagGood,
  bad: colors.tagBad,
  warn: colors.tagWarn,
};

const TAG_COLOR: Record<TagTone, string> = {
  neutral: colors.labelSecondary,
  tint: colors.blue,
  good: colors.green,
  bad: colors.red,
  warn: colors.orange,
};

function valueColor(tone: Tone | 'strong' | undefined): string {
  if (tone === undefined) return colors.labelSecondary;
  if (tone === 'strong' || tone === 'default') return colors.label;
  return TONE_COLOR[tone];
}

export default function ListRow({
  isFirst = false,
  label,
  title,
  titleTone = 'default',
  subtitle,
  measure,
  measureDim = false,
  measureCaption,
  value,
  valueTone,
  tag,
  trailing,
  onPress,
  disabled = false,
}: ListRowProps): ReactElement {
  const stacked = subtitle !== undefined;

  const content = (
    <View style={[styles.row, stacked && styles.rowStacked]}>
      {isFirst ? null : <View style={styles.separator} />}
      {stacked ? (
        <>
          <Text style={[styles.title, { color: TONE_COLOR[titleTone] }]}>{title}</Text>
          <Text style={styles.subtitle}>{subtitle}</Text>
        </>
      ) : (
        <>
          <View style={styles.labelBox}>
            {label !== undefined ? <Text style={styles.label}>{label}</Text> : null}
            {title !== undefined ? (
              <Text style={[styles.title, { color: TONE_COLOR[titleTone] }]}>{title}</Text>
            ) : null}
            {measure !== undefined ? (
              <Text style={styles.captionLine}>
                <Text style={[styles.measure, measureDim && styles.measureDim]}>{measure}</Text>
                {measureCaption !== undefined ? <Text style={styles.caption}> {measureCaption}</Text> : null}
              </Text>
            ) : null}
          </View>
          {value !== undefined ? (
            <Text style={[styles.value, { color: valueColor(valueTone) }, valueTone === 'strong' && styles.strong]}>
              {value}
            </Text>
          ) : null}
          {tag !== undefined ? (
            <Text style={[styles.tag, { backgroundColor: TAG_BACKGROUND[tag.tone], color: TAG_COLOR[tag.tone] }]}>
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
    <Pressable accessibilityRole="button" disabled={disabled} onPress={onPress} style={({ pressed }) => pressed && styles.pressed}>
      {content}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: metrics.rowGap,
    minHeight: metrics.minRowHeight,
    paddingVertical: metrics.rowPaddingVertical,
    paddingHorizontal: metrics.sideMargin,
  },
  rowStacked: { flexDirection: 'column', alignItems: 'stretch', gap: 2, paddingTop: 10, paddingBottom: 12 },
  separator: {
    position: 'absolute',
    top: 0,
    left: metrics.separatorInset,
    right: 0,
    height: metrics.hairline,
    backgroundColor: colors.separator,
  },
  labelBox: { flex: 1 },
  label: { ...type.body, color: colors.label },
  title: { ...type.headline },
  subtitle: { ...type.body, ...tabularNums, color: colors.labelSecondary },
  value: { ...type.body, ...tabularNums },
  strong: { fontWeight: type.headline.fontWeight },
  measure: { ...type.title2, ...tabularNums, color: colors.label },
  measureDim: { color: colors.labelSecondary },
  captionLine: { color: colors.label },
  caption: { ...type.footnote, ...tabularNums, color: colors.labelSecondary },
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
