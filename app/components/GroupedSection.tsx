import type { ReactElement, ReactNode } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { colors, metrics, type } from '../theme/tokens';

export interface GroupedSectionProps {
  // 13pt secondary, sentence case, 16pt from the left edge.
  header?: string;
  // Explanatory prose; may nest <Text> for emphasis.
  footer?: ReactNode;
  // Smaller gap below, for a control that belongs to the section after it.
  tight?: boolean;
  // Tertiary cell background: evidence rather than a result.
  sunken?: boolean;
  // Render children directly instead of inside the rounded white card (e.g. a segmented control).
  bare?: boolean;
  children: ReactNode;
}

export default function GroupedSection({
  header,
  footer,
  tight = false,
  sunken = false,
  bare = false,
  children,
}: GroupedSectionProps): ReactElement {
  return (
    <View style={[styles.section, tight && styles.sectionTight]}>
      {header !== undefined ? <Text style={styles.header}>{header}</Text> : null}
      {bare ? children : <View style={[styles.card, sunken && styles.cardSunken]}>{children}</View>}
      {footer !== undefined ? <Text style={styles.footer}>{footer}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  section: { marginBottom: metrics.sectionGap },
  sectionTight: { marginBottom: metrics.sectionGapTight },
  header: {
    ...type.footnote,
    color: colors.labelSecondary,
    marginBottom: metrics.headerGap,
    marginLeft: metrics.sideMargin,
  },
  card: {
    backgroundColor: colors.groupedSecondary,
    borderRadius: metrics.cardRadius,
    marginHorizontal: metrics.sideMargin,
    overflow: 'hidden',
  },
  cardSunken: { backgroundColor: colors.groupedTertiary },
  footer: {
    ...type.footnote,
    color: colors.labelSecondary,
    marginTop: metrics.headerGap,
    marginHorizontal: metrics.sideMargin,
  },
});
