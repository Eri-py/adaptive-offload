import { useMemo } from 'react';
import type { ReactElement, ReactNode } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { metrics, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';

export interface GroupedSectionProps {
  // 13pt secondary, sentence case, 16pt from the left edge.
  header?: string;
  // Explanatory prose; may nest <Text> for emphasis.
  footer?: ReactNode;
  // Smaller gap below, for a control that belongs to the section after it.
  tight?: boolean;
  // Tertiary cell background: evidence rather than a result.
  sunken?: boolean;
  // Render children directly instead of inside the rounded card (e.g. a segmented control).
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
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  return (
    <View style={[styles.section, tight && styles.sectionTight]}>
      {header !== undefined ? <Text style={styles.header}>{header}</Text> : null}
      {bare ? children : <View style={[styles.card, sunken && styles.cardSunken]}>{children}</View>}
      {footer !== undefined ? <Text style={styles.footer}>{footer}</Text> : null}
    </View>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    section: { marginBottom: metrics.sectionGap },
    sectionTight: { marginBottom: metrics.sectionGapTight },
    header: {
      ...type.footnote,
      color: theme.labelSecondary,
      marginBottom: metrics.headerGap,
      marginLeft: metrics.sideMargin,
    },
    card: {
      backgroundColor: theme.groupedSecondary,
      borderRadius: metrics.cardRadius,
      marginHorizontal: metrics.sideMargin,
      overflow: 'hidden',
    },
    cardSunken: { backgroundColor: theme.groupedTertiary },
    footer: {
      ...type.footnote,
      color: theme.labelSecondary,
      marginTop: metrics.headerGap,
      marginHorizontal: metrics.sideMargin,
    },
  });
