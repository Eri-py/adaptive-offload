import { useMemo } from 'react';
import type { ReactElement } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import type { RecordStatus } from '../hooks/useDetectionScan';
import type { ScanOutcome } from '../services/detectionScanRecord';
import { routeChip } from '../services/explain';
import type { Detection } from '../services/postprocess';
import { countByClass, objectsTitle } from '../services/resultSummary';
import { metrics, tabularNums, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';
import RouteChip from './RouteChip';

export interface ResultPanelProps {
  // What was found; null when the scan failed before an answer.
  shown: readonly Detection[] | null;
  // Null until the whole scan, including any other-path run, has finished.
  outcome: ScanOutcome | null;
  // Why the scan produced no answer.
  error: string | null;
  record: RecordStatus;
  onExplain: () => void;
  onDone: () => void;
}

// The card over the frozen frame: what was found, where it ran, and the one route into the
// explanation. A dropped record is a quiet footnote and never blocks the next scan.
export default function ResultPanel({
  shown,
  outcome,
  error,
  record,
  onExplain,
  onDone,
}: ResultPanelProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const counts = shown === null ? [] : countByClass(shown);

  return (
    <View style={styles.card}>
      <View style={styles.grabber} />
      <View style={styles.head}>
        <Text style={styles.title}>
          {error !== null ? "Couldn't detect anything" : objectsTitle(shown?.length ?? 0)}
        </Text>
        {error !== null ? null : outcome !== null ? (
          <RouteChip chip={routeChip(outcome)} />
        ) : (
          <View style={styles.finishing}>
            <ActivityIndicator size="small" />
            <Text style={styles.finishingText}>Finishing…</Text>
          </View>
        )}
      </View>

      {error !== null ? (
        <Text style={styles.errorText}>{error}</Text>
      ) : (
        <View style={styles.objects}>
          {counts.map((c) => (
            <Text key={c.className} style={styles.object}>
              <Text style={styles.objectCount}>{c.count}</Text> {c.className}
            </Text>
          ))}
        </View>
      )}

      <View style={styles.actions}>
        {error !== null ? null : (
          <Pressable
            accessibilityRole="button"
            disabled={outcome === null}
            onPress={onExplain}
            style={({ pressed }) => [
              styles.button,
              styles.buttonGray,
              (pressed || outcome === null) && styles.dimmed,
            ]}
          >
            <Text style={styles.buttonGrayLabel}>How did it get this?</Text>
          </Pressable>
        )}
        <Pressable
          accessibilityRole="button"
          onPress={onDone}
          style={({ pressed }) => [styles.button, styles.buttonFilled, pressed && styles.dimmed]}
        >
          <Text style={styles.buttonFilledLabel}>Done</Text>
        </Pressable>
      </View>

      {record.status === 'dropped' ? (
        <Text style={styles.footnote}>This scan was not recorded on the server.</Text>
      ) : null}
    </View>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    card: {
      position: 'absolute',
      left: 0,
      right: 0,
      bottom: 0,
      paddingBottom: 34,
      borderTopLeftRadius: metrics.cardRadius,
      borderTopRightRadius: metrics.cardRadius,
      backgroundColor: theme.groupedBackground,
      shadowColor: theme.shadow,
      shadowOpacity: 0.25,
      shadowRadius: 20,
      shadowOffset: { width: 0, height: -10 },
    },
    grabber: {
      width: 36,
      height: 5,
      borderRadius: 999,
      alignSelf: 'center',
      marginTop: 5,
      backgroundColor: theme.labelTertiary,
    },
    head: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
      paddingHorizontal: metrics.sideMargin,
      paddingTop: 14,
      paddingBottom: 10,
    },
    title: { ...type.title2, fontSize: 20, color: theme.label },
    finishing: { flexDirection: 'row', alignItems: 'center', gap: 6 },
    finishingText: { ...type.footnote, color: theme.labelSecondary },
    objects: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: 6,
      paddingHorizontal: metrics.sideMargin,
      paddingBottom: 16,
    },
    object: {
      ...type.subheadline,
      ...tabularNums,
      fontWeight: '400',
      color: theme.label,
      backgroundColor: theme.groupedSecondary,
      paddingHorizontal: 10,
      paddingVertical: 6,
      borderRadius: 8,
      overflow: 'hidden',
    },
    objectCount: { fontWeight: '600' },
    errorText: {
      ...type.footnote,
      color: theme.labelSecondary,
      paddingHorizontal: metrics.sideMargin,
      paddingBottom: 16,
    },
    actions: { flexDirection: 'row', gap: 10, paddingHorizontal: metrics.sideMargin },
    button: {
      flex: 1,
      minHeight: metrics.buttonHeight,
      borderRadius: metrics.buttonRadius,
      alignItems: 'center',
      justifyContent: 'center',
    },
    buttonGray: { backgroundColor: theme.fillTertiary },
    buttonFilled: { backgroundColor: theme.blue },
    buttonGrayLabel: { ...type.headline, color: theme.blue },
    buttonFilledLabel: { ...type.headline, color: theme.white },
    dimmed: { opacity: 0.4 },
    footnote: {
      ...type.footnote,
      color: theme.labelTertiary,
      textAlign: 'center',
      marginTop: 12,
      paddingHorizontal: metrics.sideMargin,
    },
  });
