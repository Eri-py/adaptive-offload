import { useMemo } from 'react';
import type { ReactElement } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import type { ScanOutcome } from '../services/detectionScanRecord';
import { summarize } from '../services/sessionSummary';
import { metrics, tabularNums, type } from '../theme/tokens';
import type { Palette } from '../theme/tokens';
import { useTheme } from '../theme/useTheme';
import GroupedSection from './GroupedSection';
import ListRow from './ListRow';
import SheetFrame from './SheetFrame';

export interface SessionSummarySheetProps {
  visible: boolean;
  outcomes: readonly ScanOutcome[];
  onReset: () => void;
  onClose: () => void;
}

function formatMs(ms: number): string {
  return `${Math.round(ms).toLocaleString('en-US')} ms`;
}

function formatCompute(gflops: number): string {
  return gflops >= 1000 ? `${(gflops / 1000).toFixed(1)} TFLOPs` : `${gflops.toFixed(1)} GFLOPs`;
}

// The cascade's whole case in one sheet: server work avoided, set against the phone time thrown
// away and the objects missed.
export default function SessionSummarySheet({
  visible,
  outcomes,
  onReset,
  onClose,
}: SessionSummarySheetProps): ReactElement {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const summary = useMemo(() => summarize(outcomes), [outcomes]);
  const { split, missed } = summary;
  const sampleScans = outcomes.filter((o) => o.known !== null).length;

  const legend = [
    { label: `Phone ${split.phone}`, count: split.phone, color: theme.green },
    { label: `Server ${split.server}`, count: split.server, color: theme.blue },
    { label: `Kept, too slow ${split.kept}`, count: split.kept, color: theme.orange },
  ];

  return (
    <SheetFrame
      visible={visible}
      title="This session"
      leftLabel="Reset"
      onLeft={onReset}
      onClose={onClose}
    >
      <View style={styles.stats}>
        <View style={styles.stat}>
          <Text style={styles.statNum}>{summary.scanCount}</Text>
          <Text style={styles.statLabel}>scans</Text>
        </View>
        <View style={styles.stat}>
          <Text style={[styles.statNum, { color: theme.green }]}>{summary.serverCallsAvoided}</Text>
          <Text style={styles.statLabel}>server calls avoided</Text>
        </View>
        <View style={styles.stat}>
          <Text style={styles.statNum}>
            {summary.serverComputeSavedMs === null ? '—' : formatMs(summary.serverComputeSavedMs)}
          </Text>
          <Text style={styles.statLabel}>server GPU saved</Text>
        </View>
      </View>

      <GroupedSection header="Where scans ran" bare tight>
        <View style={styles.shareBar}>
          {legend
            .filter((item) => item.count > 0)
            .map((item) => (
              <View key={item.label} style={{ flex: item.count, backgroundColor: item.color }} />
            ))}
        </View>
        <View style={styles.legend}>
          {legend.map((item) => (
            <View key={item.label} style={styles.legendItem}>
              <View style={[styles.swatch, { backgroundColor: item.color }]} />
              <Text style={styles.legendText}>{item.label}</Text>
            </View>
          ))}
        </View>
      </GroupedSection>

      <GroupedSection header="Saved">
        <ListRow
          isFirst
          label="Round trips skipped"
          value={`≈ ${formatMs(summary.roundTripsSkippedMs)}`}
          valueTone="strong"
        />
        <ListRow
          label="Server compute avoided"
          value={formatCompute(summary.gflopsAvoided)}
          valueTone="strong"
        />
        <ListRow
          label="Photos not uploaded"
          value={String(summary.photosNotUploaded)}
          valueTone="strong"
        />
      </GroupedSection>

      <GroupedSection
        header="Cost"
        footer={`Accuracy is only counted on bundled samples, which have known answers. ${sampleScans} of this session's ${summary.scanCount} scans were samples.`}
      >
        <ListRow
          isFirst
          label="Phone time spent then discarded"
          value={`+${formatMs(summary.phoneTimeDiscardedMs)}`}
          valueTone="strong"
        />
        <ListRow
          label="Objects missed vs server"
          source="sample"
          value={missed.samples === 0 ? 'Not yet measured' : `${missed.objects} of ${missed.known}`}
        />
      </GroupedSection>
    </SheetFrame>
  );
}

const createStyles = (theme: Palette) =>
  StyleSheet.create({
    stats: {
      flexDirection: 'row',
      gap: 8,
      marginHorizontal: metrics.sideMargin,
      marginBottom: metrics.sectionGap,
    },
    stat: {
      flex: 1,
      padding: 12,
      borderRadius: metrics.cardRadius,
      backgroundColor: theme.groupedSecondary,
    },
    statNum: { ...type.title2, ...tabularNums, fontWeight: '700', color: theme.label },
    statLabel: { ...type.footnote, lineHeight: 16, color: theme.labelSecondary },
    shareBar: {
      flexDirection: 'row',
      height: 8,
      borderRadius: 999,
      overflow: 'hidden',
      marginHorizontal: metrics.sideMargin,
      marginTop: 4,
      marginBottom: 6,
      backgroundColor: theme.fillTertiary,
    },
    legend: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: 14,
      paddingHorizontal: metrics.sideMargin,
    },
    legendItem: { flexDirection: 'row', alignItems: 'center', gap: 5 },
    swatch: { width: 8, height: 8, borderRadius: 2 },
    legendText: { ...type.footnote, color: theme.labelSecondary },
  });
